"""
Projeto Final M3 – Classificação de imagens com upscaling (CIFAR-10)
Pontuação extra: classificação pela webcam (inferência em CPU)

Estrutura de pastas (copiar do Drive: MyDrive/PDI_M3/):
    webcam.py
    requirements.txt
    modelos/       -> resultados.json + <variante>.keras
    modelos_sr/    -> ESPCN_x3.pb (ou FSRCNN_x3.pb)

Uso:
    python webcam.py                      # modelo da webcam (ou a melhor variante), câmera 0
    python webcam.py --camera 1           # outra câmera
    python webcam.py --variante A_original
    python webcam.py --zoom 0.5           # quadrado = 50% da altura da imagem

Teclas:
    ESPAÇO   tira a foto e classifica / volta ao vivo
    V        alterna a variante (modelo)
    T        liga/desliga o TTA (média de várias versões da imagem)
    + / -    zoom (diminui/aumenta o quadrado verde)
    S        salva a tela atual em capturas/
    Q / ESC  sai
"""
import os
import sys
import json
import time
import argparse
import logging
import threading
import traceback
import faulthandler
import unicodedata
from collections import deque

os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')   # menos log do TensorFlow

import numpy as np
import cv2

# =====================================================================
# CONFIGURAÇÃO
# =====================================================================
JANELA = 'PDI M3 - Classificacao CIFAR-10 (webcam)'
INTERVALO_S = 0.1         # pausa entre predições no modo ao vivo (libera a CPU)
SUAVIZACAO = 5            # média das últimas N predições (evita "piscar")
ZOOM_PADRAO = 0.4         # lado do quadrado = 40% da altura da imagem
ZOOM_MIN, ZOOM_MAX, ZOOM_PASSO = 0.2, 1.0, 0.05
TTA_PADRAO = True         # média de 6 versões: 3 zooms x (normal + espelhada)
ARQUIVO_LOG = 'webcam_log.txt'
log = logging.getLogger('webcam')


def configurar_log(pasta):
    # Registra tudo em webcam_log.txt, inclusive erros e quedas do programa
    caminho = os.path.join(pasta, ARQUIVO_LOG)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s  %(message)s',
                        handlers=[logging.FileHandler(caminho, encoding='utf-8'),
                                  logging.StreamHandler(sys.stdout)])
    # Quedas "nativas" (sem mensagem de erro do Python) também vão para o log
    faulthandler.enable(open(caminho, 'a', encoding='utf-8'), all_threads=True)
    log.info('=' * 60)
    log.info(f'Início | Python {sys.version.split()[0]} | OpenCV {cv2.__version__}')
ALTURA_TELA = 480
LARGURA_PAINEL = 380


# =====================================================================
# PIPELINE DE IMAGEM (igual aos notebooks 1 e 2)
# =====================================================================
def clahe_lab(img, clip=2.0):
    # CLAHE só na luminância (L), preservando as cores (a, b)
    tiles = max(1, img.shape[0] // 24)                 # janelas de ~24 px
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=clip, tileGridSize=(tiles, tiles)).apply(l)
    return cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2RGB)


def unsharp(img, quantidade=0.8):
    # Unsharp mask: realça as altas frequências (bordas)
    sigma = max(0.5, img.shape[0] / 96)                # sigma 1.0 em 96 px, 0.5 em 32 px
    borrada = cv2.GaussianBlur(img, (0, 0), sigma)
    return cv2.addWeighted(img, 1 + quantidade, borrada, -quantidade, 0)


def bilateral(img):
    # Suavização que preserva bordas
    return cv2.bilateralFilter(img, 5, 40, 40)


FILTROS = {'clahe': clahe_lab, 'unsharp': unsharp, 'bilateral': bilateral}


def preprocessar(img, etapas):
    for nome in etapas:
        img = FILTROS[nome](img)
    return img


def recorte_central(img, zoom=1.0):
    # Recorte quadrado central (o CIFAR é quadrado e centralizado no objeto).
    # zoom < 1 = quadrado menor (zoom digital): o objeto ocupa mais da imagem.
    # Não perde qualidade, porque a imagem é reduzida para 32x32 de qualquer jeito.
    h, w = img.shape[:2]
    lado = max(1, int(min(h, w) * zoom))
    y0, x0 = (h - lado) // 2, (w - lado) // 2
    return img[y0:y0 + lado, x0:x0 + lado], (x0, y0, lado)


# =====================================================================
# CLASSIFICADOR
# =====================================================================
class Classificador:
    def __init__(self, pasta):
        caminho_res = os.path.join(pasta, 'modelos', 'resultados.json')
        if not os.path.exists(caminho_res):
            sys.exit(f'Não achei {caminho_res}. Copie a pasta "modelos" do Drive (PDI_M3/modelos).')
        with open(caminho_res, encoding='utf-8') as f:
            res = json.load(f)

        cfg = res['config']
        self.pasta = pasta
        self.escala = cfg['escala']
        self.tam_orig = cfg['tam_orig']
        self.classes = cfg['classes']
        self.variantes = res['config_variantes']
        self.resultados = res['variantes']
        self.melhor = res['melhor']
        self.padrao = res.get('webcam', self.melhor)     # modelo próprio para a webcam, se existir
        self.sr = {}
        self.modelos = {}
        self.lock = threading.Lock()
        self.tta = TTA_PADRAO
        # Só as variantes cujo .keras foi copiado
        self.disponiveis = [v for v in self.resultados
                            if os.path.exists(self._caminho_modelo(v))]
        if not self.disponiveis:
            sys.exit('Nenhum arquivo .keras encontrado em modelos/.')

    def _caminho_modelo(self, variante):
        return os.path.join(self.pasta, 'modelos', f'{variante}.keras')

    def _modelo(self, variante):
        # Carrega o modelo e transforma em grafo compilado (tf.function).
        # Chamar o modelo direto (modo eager) na CPU é bem mais lento.
        if variante not in self.modelos:
            import keras
            import tensorflow as tf
            log.info(f'Carregando modelo {variante}...')
            modelo = keras.models.load_model(self._caminho_modelo(variante), compile=False)
            tam = int(modelo.inputs[0].shape[1])
            funcao = tf.function(lambda x: modelo(x, training=False),
                                 input_signature=[tf.TensorSpec([None, tam, tam, 3], tf.float32)])
            funcao(tf.zeros([1, tam, tam, 3]))        # aquecimento: a 1ª chamada compila o grafo
            self.modelos[variante] = funcao
            log.info(f'Modelo {variante} pronto (entrada {tam}x{tam})')
        return self.modelos[variante]

    def _super_res(self, metodo):
        if metodo not in self.sr:
            caminho = os.path.join(self.pasta, 'modelos_sr', f'{metodo.upper()}_x{self.escala}.pb')
            if not os.path.exists(caminho):
                sys.exit(f'Não achei {caminho}. Copie a pasta "modelos_sr" do Drive.')
            sr = cv2.dnn_superres.DnnSuperResImpl_create()
            sr.readModel(caminho)
            sr.setModel(metodo, self.escala)
            self.sr[metodo] = sr
        return self.sr[metodo]

    def upscale(self, img, metodo):
        # img: RGB uint8
        if metodo == 'nenhum':
            return img
        if metodo == 'bicubico':
            return cv2.resize(img, None, fx=self.escala, fy=self.escala,
                              interpolation=cv2.INTER_CUBIC)
        bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        return cv2.cvtColor(self._super_res(metodo).upsample(bgr), cv2.COLOR_BGR2RGB)

    def preparar(self, frame_rgb, variante, zoom=1.0):
        # frame -> recorte central -> 32x32 -> upscaling -> filtros
        info = self.variantes[variante]
        quadrado, _ = recorte_central(frame_rgb, zoom)
        img32 = cv2.resize(quadrado, (self.tam_orig, self.tam_orig), interpolation=cv2.INTER_AREA)
        return preprocessar(self.upscale(img32, info['metodo']), info['etapas'])

    def prever(self, frame_rgb, variante, zoom=1.0, tta=None):
        # TTA (test-time augmentation): classifica 6 versões da mesma imagem
        # (zoom 80%, 100% e 125%, normal e espelhada) e tira a média.
        # Deixa a predição mais estável quando o objeto não está bem enquadrado.
        tta = self.tta if tta is None else tta
        # Lock: a super-resolução do OpenCV não pode rodar em duas threads ao mesmo tempo
        with self.lock:
            pronta = self.preparar(frame_rgb, variante, zoom)
            lote = [pronta]
            if tta:
                for z in (zoom * 0.8, min(1.0, zoom * 1.25)):
                    lote.append(self.preparar(frame_rgb, variante, z))
                lote += [im[:, ::-1] for im in lote]
            saida = self._modelo(variante)(np.stack(lote).astype('float32'))
        return np.asarray(saida).mean(axis=0), pronta


# =====================================================================
# PREDIÇÃO EM SEGUNDO PLANO
# =====================================================================
class Preditor(threading.Thread):
    # Roda o modelo numa thread separada: a câmera continua fluida
    # enquanto a predição do frame anterior está sendo calculada.
    def __init__(self, clf, variante, zoom):
        super().__init__(daemon=True)
        self.clf = clf
        self.variante = variante
        self.zoom = zoom
        self.lock = threading.Lock()
        self.frame = None                       # último frame recebido (RGB)
        self.resultado = None                   # (probs suavizadas, imagem do modelo)
        self.historico = deque(maxlen=SUAVIZACAO)
        self.ativo = True

    def enviar(self, frame_rgb):
        with self.lock:
            self.frame = frame_rgb

    def trocar_variante(self, variante):
        with self.lock:
            self.variante = variante
            self.historico.clear()
            self.resultado = None

    def trocar_zoom(self, zoom):
        with self.lock:
            self.zoom = zoom
            self.historico.clear()

    def run(self):
        while self.ativo:
            with self.lock:
                frame, self.frame = self.frame, None
                variante, zoom = self.variante, self.zoom
            if frame is None:
                time.sleep(0.01)
                continue
            try:
                p, pronta = self.clf.prever(frame, variante, zoom)
            except Exception:
                log.error('ERRO na predição:\n' + traceback.format_exc())
                time.sleep(1)
                continue
            with self.lock:
                if variante == self.variante and zoom == self.zoom:   # ignora se trocou no meio
                    self.historico.append(p)
                    self.resultado = (np.mean(self.historico, axis=0), pronta)
            time.sleep(INTERVALO_S)


# =====================================================================
# DESENHO DA TELA
# =====================================================================
def sem_acento(txt):
    # As fontes do OpenCV não desenham acentos
    return unicodedata.normalize('NFKD', txt).encode('ascii', 'ignore').decode()


def escrever(img, txt, pos, escala=0.55, cor=(235, 235, 235), esp=1, fundo=False):
    txt = sem_acento(txt)
    if fundo:
        # Fundo escuro atrás do texto (legível sobre a imagem da câmera)
        (lt, at), base = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, escala, esp)
        x, y = pos
        cv2.rectangle(img, (x - 6, y - at - 6), (x + lt + 6, y + base + 4), (25, 25, 25), -1)
    cv2.putText(img, txt, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, cor, esp, cv2.LINE_AA)


def montar_tela(frame_bgr, pronta_rgb, probs, clf, variante, congelado, zoom):
    # ----- câmera (espelhada só para exibição) -----
    h, w = frame_bgr.shape[:2]
    cam = cv2.resize(frame_bgr, (int(w * ALTURA_TELA / h), ALTURA_TELA))
    cam = cv2.flip(cam, 1)
    _, (x0, y0, lado) = recorte_central(cam, zoom)
    cor_roi = (60, 60, 230) if congelado else (80, 200, 80)
    cv2.rectangle(cam, (x0, y0), (x0 + lado - 1, y0 + lado - 1), cor_roi, 2)
    escrever(cam, 'FOTO' if congelado else 'AO VIVO', (14, 32), 0.8, cor_roi, 2, fundo=True)
    escrever(cam, f'zoom {zoom:.0%} (+/-)  TTA {"on" if clf.tta else "off"} (T)', (cam.shape[1] - 300, 32),
             0.55, fundo=True)
    escrever(cam, 'objeto preenchendo o quadrado, de lado', (14, ALTURA_TELA - 16), 0.5, fundo=True)

    # ----- painel lateral -----
    painel = np.full((ALTURA_TELA, LARGURA_PAINEL, 3), 32, np.uint8)
    if probs is None:
        # Ainda sem predição (início ou logo após trocar de modelo)
        escrever(painel, 'Analisando...', (14, 40), 0.8, (180, 180, 180), 2)
        escrever(painel, f'Modelo: {variante}', (14, 76), 0.5)
        return np.hstack([cam, painel])
    escrever(painel, 'Entrada do modelo', (14, 26), 0.55, (180, 180, 180))
    lado_prev = 176
    prev = cv2.resize(cv2.cvtColor(pronta_rgb, cv2.COLOR_RGB2BGR), (lado_prev, lado_prev),
                      interpolation=cv2.INTER_NEAREST)
    xp = (LARGURA_PAINEL - lado_prev) // 2
    painel[38:38 + lado_prev, xp:xp + lado_prev] = prev
    escrever(painel, f'{pronta_rgb.shape[1]}x{pronta_rgb.shape[0]}', (xp, 38 + lado_prev + 18), 0.45,
             (160, 160, 160))

    # Predição principal
    top = np.argsort(probs)[::-1][:3]
    y = 262
    escrever(painel, clf.classes[top[0]].upper(), (14, y), 1.0, (90, 230, 120), 2)
    escrever(painel, f'{probs[top[0]]:.1%}', (LARGURA_PAINEL - 92, y), 0.8, (90, 230, 120), 2)

    # Top-3 em barras
    y += 22
    for i in top:
        escrever(painel, clf.classes[i], (14, y + 14), 0.5)
        largura = int((LARGURA_PAINEL - 150) * float(probs[i]))
        cv2.rectangle(painel, (110, y), (110 + largura, y + 16), (90, 180, 90), -1)
        cv2.rectangle(painel, (110, y), (LARGURA_PAINEL - 40, y + 16), (90, 90, 90), 1)
        escrever(painel, f'{probs[i]:.0%}', (LARGURA_PAINEL - 36, y + 14), 0.45)
        y += 26

    # Modelo e acurácia de teste (exigência do enunciado)
    acc = clf.resultados[variante]['acurácia teste']
    y += 18
    escrever(painel, f'Modelo: {variante}', (14, y), 0.5)
    escrever(painel, f'Acuracia no teste: {acc:.2%}', (14, y + 22), 0.6, (120, 200, 255), 2)

    # Teclas
    escrever(painel, 'ESPACO foto  V modelo  +/- zoom  S salvar  Q sair', (14, ALTURA_TELA - 14), 0.38,
             (160, 160, 160))
    return np.hstack([cam, painel])


# =====================================================================
# CÂMERA E LOOP PRINCIPAL
# =====================================================================
def abrir_camera(indice):
    # No Windows o DirectShow abre a câmera bem mais rápido
    backend = cv2.CAP_DSHOW if sys.platform.startswith('win') else cv2.CAP_ANY
    cap = cv2.VideoCapture(indice, backend)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not cap.isOpened():
        sys.exit(f'Não consegui abrir a câmera {indice}. Tente --camera 1 ou feche outros apps usando a câmera.')
    return cap


def ler_frame(cap, indice):
    # No Windows a câmera às vezes falha em algumas leituras (principalmente logo
    # depois de abrir). Tenta de novo e, se continuar, reabre a câmera.
    for tentativa in range(3):
        for _ in range(20):
            ok, frame = cap.read()
            if ok and frame is not None:
                return cap, frame
            time.sleep(0.05)
        log.info(f'Câmera sem imagem; reabrindo (tentativa {tentativa + 1}/3)...')
        cap.release()
        time.sleep(0.5)
        cap = abrir_camera(indice)
    return cap, None


def main():
    parser = argparse.ArgumentParser(description='Classificação CIFAR-10 pela webcam')
    parser.add_argument('--camera', type=int, default=0, help='índice da câmera (padrão 0)')
    parser.add_argument('--variante', default=None, help='variante do modelo (padrão: B_robusto, se existir)')
    parser.add_argument('--zoom', type=float, default=ZOOM_PADRAO,
                        help='lado do quadrado em fração da altura (0.3 a 1.0)')
    parser.add_argument('--pasta', default=os.path.dirname(os.path.abspath(__file__)),
                        help='pasta com modelos/ e modelos_sr/')
    args = parser.parse_args()
    configurar_log(args.pasta)

    if not hasattr(cv2, 'dnn_superres'):
        sys.exit('Falta o opencv-contrib-python. Rode: pip install -r requirements.txt')

    clf = Classificador(args.pasta)
    variante = args.variante or clf.padrao
    if variante not in clf.disponiveis:
        variante = clf.disponiveis[0]
        log.info(f'Variante pedida não encontrada; usando {variante}.')
    log.info('Variantes disponíveis: ' + ', '.join(clf.disponiveis))
    # Carrega só o modelo inicial. Os outros carregam quando a tecla V pede
    # (economiza memória: cada modelo ocupa algumas centenas de MB na CPU).
    vazio = np.zeros((480, 640, 3), np.uint8)
    log.info('Preparando o modelo (pode levar até 1 minuto na primeira vez)...')
    clf.prever(vazio, variante)

    log.info('Abrindo a câmera...')
    cap = abrir_camera(args.camera)
    pasta_capturas = os.path.join(args.pasta, 'capturas')
    zoom = min(ZOOM_MAX, max(ZOOM_MIN, args.zoom))
    preditor = Preditor(clf, variante, zoom)
    preditor.start()
    congelado = None                            # (frame, pronta, probs) da foto

    print('ESPAÇO = foto | V = modelo | S = salvar | Q/ESC = sair')
    while True:
        if congelado is None:
            cap, frame = ler_frame(cap, args.camera)
            if frame is None:
                log.info('SAÍDA: a câmera parou de enviar imagens (mesmo após reabrir 3 vezes)')
                break
            preditor.enviar(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            resultado = preditor.resultado
            probs, pronta = resultado if resultado is not None else (None, None)
            tela = montar_tela(frame, pronta, probs, clf, variante, False, zoom)
        else:
            tela = montar_tela(*congelado, clf, variante, True, zoom)

        cv2.imshow(JANELA, tela)
        tecla = cv2.waitKey(1) & 0xFF

        if tecla in (ord('q'), 27):
            log.info('SAÍDA: tecla Q/ESC')
            break
        elif tecla == ord(' '):
            if congelado is None:
                # Foto: classifica o frame atual, sem média
                p, pr = clf.prever(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), variante, zoom)
                congelado = (frame.copy(), pr, p)
                top = np.argsort(p)[::-1][:3]
                log.info(f'FOTO | {variante} | zoom {zoom:.0%} | TTA {clf.tta} | ' +
                         ', '.join(f'{clf.classes[i]} {p[i]:.0%}' for i in top))
            else:
                congelado = None
                preditor.trocar_variante(variante)   # limpa a média das predições antigas
        elif tecla == ord('v'):
            variante = clf.disponiveis[(clf.disponiveis.index(variante) + 1) % len(clf.disponiveis)]
            log.info(f'Modelo -> {variante}')
            preditor.trocar_variante(variante)
            if congelado is not None:
                # Reclassifica a mesma foto com o novo modelo
                foto = congelado[0]
                p, pr = clf.prever(cv2.cvtColor(foto, cv2.COLOR_BGR2RGB), variante, zoom)
                congelado = (foto, pr, p)
        elif tecla in (ord('+'), ord('='), ord('-'), ord('_')):
            # + aproxima (quadrado menor), - afasta (quadrado maior)
            passo = -ZOOM_PASSO if tecla in (ord('+'), ord('=')) else ZOOM_PASSO
            zoom = round(min(ZOOM_MAX, max(ZOOM_MIN, zoom + passo)), 2)
            preditor.trocar_zoom(zoom)
            if congelado is not None:
                foto = congelado[0]
                p, pr = clf.prever(cv2.cvtColor(foto, cv2.COLOR_BGR2RGB), variante, zoom)
                congelado = (foto, pr, p)
        elif tecla == ord('t'):
            clf.tta = not clf.tta
            log.info(f'TTA -> {clf.tta}')
            preditor.trocar_zoom(zoom)               # limpa a média das predições antigas
            if congelado is not None:
                foto = congelado[0]
                p, pr = clf.prever(cv2.cvtColor(foto, cv2.COLOR_BGR2RGB), variante, zoom)
                congelado = (foto, pr, p)
        elif tecla == ord('s'):
            os.makedirs(pasta_capturas, exist_ok=True)
            nome = os.path.join(pasta_capturas, f'captura_{time.strftime("%Y%m%d_%H%M%S")}.png')
            cv2.imwrite(nome, tela)
            log.info(f'Salvo: {nome}')

        if cv2.getWindowProperty(JANELA, cv2.WND_PROP_VISIBLE) < 1:
            log.info('SAÍDA: janela fechada (ou o Windows informou a janela como invisível)')
            break

    preditor.ativo = False
    cap.release()
    cv2.destroyAllWindows()


if __name__ == '__main__':
    try:
        main()
    except SystemExit as e:
        log.error(f'SAÍDA: {e}')
        raise
    except BaseException:
        # Qualquer erro do Python vai para o log antes de fechar
        log.error('ERRO:\n' + traceback.format_exc())
        raise
