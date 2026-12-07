#!/usr/bin/env python3
"""Gera o corpus PT-BR (TTS neural) do Rodin ASR Lab.

Vozes: pt-BR-FranciscaNeural / pt-BR-AntonioNeural (edge-tts, Microsoft).
Saidas: audio/*.wav (16 kHz mono pcm_s16le) + references/*.txt (texto-fonte exato).
IMPORTANTE: corpus sintetico (TTS), nao fala humana espontanea real.
Uso: ~/venvs/rodin-asr/bin/python scripts/gerar_corpus.py
"""
import asyncio
import subprocess
from pathlib import Path

import edge_tts

BASE = Path(__file__).resolve().parent.parent
AUDIO = BASE / "audio"
REFS = BASE / "references"
TMP = BASE / "audio" / "_tmp"
AUDIO.mkdir(parents=True, exist_ok=True)
REFS.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)

FRANCISCA = "pt-BR-FranciscaNeural"
ANTONIO = "pt-BR-AntonioNeural"

TEXTOS = {
    "10s": (
        FRANCISCA,
        "Hoje eu vou testar a transcrição de voz no Android. O modelo precisa "
        "reconhecer português brasileiro com rapidez, mesmo quando aparecem "
        "termos técnicos como Vulkan e ONNX Runtime durante a fala.",
    ),
    "30s": (
        ANTONIO,
        "A ideia é usar o reconhecimento de voz dentro do teclado, para eu "
        "ditar mensagens sem precisar digitar. Se a transcrição for rápida, "
        "o texto vai aparecendo enquanto eu falo. Mas se o modelo for lento, "
        "a experiência fica ruim, porque eu termino de falar e preciso "
        "esperar vários segundos até o resultado aparecer na tela do celular.",
    ),
    "60s": (
        FRANCISCA,
        "Esse projeto começou com uma pergunta simples: será que o celular "
        "consegue transcrever a minha voz em português sem depender da "
        "nuvem? O aparelho tem um chip MediaTek Dimensity, uma GPU Mali e "
        "uma unidade de inteligência artificial dedicada. Cada parte desse "
        "hardware pode ajudar de um jeito diferente. A CPU é a opção mais "
        "simples, porque já funciona em qualquer aplicativo. A GPU pode "
        "acelerar as contas mais pesadas, principalmente as operações com "
        "matrizes grandes. Já a NPU foi feita para redes neurais pequenas e "
        "eficientes, mas nem todo modelo roda bem nela. Para comparar de "
        "verdade, precisamos usar o mesmo áudio nos três caminhos, medir o "
        "tempo de resposta e conferir a qualidade do texto final.",
    ),
    "technical": (
        FRANCISCA,
        "O teste técnico de hoje roda em Android, com Arch Linux em chroot. "
        "O ambiente usa Bun para automação, Rust e Python nos scripts, e o "
        "OpenCode como ferramenta principal de desenvolvimento. Na GPU, o "
        "driver expõe Vulkan, e a camada WebGPU pode ser usada pelo Chrome "
        "para executar o encoder do modelo. A API NNAPI aparece como ponte "
        "para a NPU da MediaTek, mas só aceita tipos como INT8 em muitas "
        "operações, sem suporte direto a INT4. O runtime ONNX Runtime "
        "pretende rodar um encoder FastConformer com decoder RNNT, enquanto "
        "o ganho de áudio usa filtros mel. O acesso root vem do KernelSU, e "
        "o laboratório remoto é alcançado pela rede Tailscale. Tudo isso "
        "roda no chip Dimensity, com a GPU Mali-G720 processando os "
        "modelos mais pesados.",
    ),
    "spontaneous": (
        ANTONIO,
        "Então, tipo assim, ontem eu tava testando o ditado por voz no "
        "celular e... sabe quando você fala rápido demais e ele entende "
        "tudo errado? Pois é. Aí eu falei mais devagar, uma palavra de cada "
        "vez, quer dizer, com mais calma, e o resultado melhorou bastante. "
        "Só que, hã, o problema é que eu uso óculos, o microfone fica longe "
        "da boca quando eu tô deitado... enfim. Eu acho que o segredo é "
        "tentar de novo, repetir a frase, porque na segunda tentativa ele "
        "acerta. E olha que eu nem tava em lugar barulhento, era só a "
        "minha sala mesmo, com a televisão ligada ao fundo. Acho que foi "
        "isso que atrapalhou um pouco, tipo, o barulho da televisão.",
    ),
    "long_a": (
        FRANCISCA,
        "A história desse aparelho começa com a frustração de depender "
        "sempre da internet. Cada vez que eu queria transcrever um áudio, "
        "precisava enviar o arquivo para um servidor distante, esperar a "
        "resposta e torcer para que a rede estivesse boa naquele momento. "
        "Em casa funciona, mas na rua, no ônibus ou em qualquer lugar com "
        "sinal fraco, o serviço simplesmente não responde. Foi por isso que "
        "eu comecei a procurar alternativas que rodassem diretamente no "
        "chip do telefone. A primeira descoberta foi que o processador "
        "moderno já é bastante capaz: ele tem instruções vetoriais largas, "
        "suporte a ponto flutuante em meia precisão e operações inteiras "
        "pensadas para redes neurais. A segunda descoberta é que a GPU, "
        "mesmo sendo feita principalmente para jogos, também serve para "
        "multiplicar matrizes gigantes com muita rapidez. E a terceira é "
        "que existe um bloco dedicado dentro do chip, feito só para "
        "inferência, capaz de entregar centenas de operações por segundo "
        "consumindo pouquíssima energia. Cada um desses caminhos tem "
        "limitações próprias, e a tarefa deste laboratório é medir todas "
        "elas com áudios reais em português brasileiro.",
    ),
    "long_b": (
        ANTONIO,
        "Para entender a transcrição automática, ajuda pensar no caminho "
        "que o som faz dentro do modelo. Primeiro, o áudio é convertido em "
        "um espectro de frequências, organizado em filtros mel que imitam a "
        "forma como ouvimos os sons da fala. Depois, o encoder transforma "
        "esse espectro em representações abstratas, prestando atenção no "
        "contexto de cada trecho, tanto no que veio antes quanto no que vem "
        "depois. Em seguida, o decoder monta a sequência palavra por "
        "palavra, decidindo a cada passo qual é o próximo símbolo provável. "
        "Modelos modernos fazem tudo isso em streaming, ou seja, processam "
        "pedaços curtos de áudio à medida que eles chegam, sem esperar o "
        "arquivo inteiro terminar. Isso é essencial para um teclado, porque "
        "o usuário espera ver as primeiras palavras quase no momento em que "
        "termina de falar a frase. A quantização entra nesse cenário como "
        "uma forma de encolher o modelo: em vez de guardar cada peso com "
        "trinta e dois bits, guardamos resumos em oito ou até quatro bits, "
        "o que reduz o tamanho, diminui a memória ocupada e acelera a "
        "leitura dos pesos durante a inferência. O preço é uma pequena "
        "perda de qualidade, que precisa ser medida caso a caso.",
    ),
    "long_c": (
        FRANCISCA,
        "No dia a dia, eu uso ditado por voz o tempo todo. Respondo "
        "mensagens no trânsito, registro ideias durante uma caminhada e "
        "escrevo textos longos quando estou longe do computador. Nesses "
        "momentos, a velocidade importa tanto quanto a precisão. Um modelo "
        "lento obriga a pessoa a falar, parar, esperar e editar o texto "
        "depois, o que quebra completamente o fluxo do pensamento. Um "
        "modelo rápido, ao contrário, se comporta quase como digitar: a "
        "frase aparece enquanto ainda está sendo falada, e a correção de um "
        "nome próprio ou de um termo técnico vira um detalhe pequeno. Por "
        "isso, este laboratório mede três coisas ao mesmo tempo: quanto "
        "tempo leva para o primeiro texto aparecer, quanto tempo leva para "
        "a transcrição completa terminar e quantos erros aparecem no "
        "resultado final. Também registramos a temperatura do aparelho, "
        "porque um modelo que esquenta demais vai perder desempenho depois "
        "de alguns minutos de uso contínuo. No fim, a decisão não é só "
        "qual modelo é mais rápido em um teste curto, e sim qual deles "
        "continua rápido, preciso e confortável depois de dez minutos de "
        "ditado sem parar.",
    ),
}


async def gerar(nome: str, voz: str, texto: str) -> Path:
    mp3 = TMP / f"{nome}.mp3"
    wav = TMP / f"{nome}.wav"
    await edge_tts.Communicate(texto, voz).save(str(mp3))
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(mp3),
         "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)],
        check=True,
    )
    (REFS / f"{nome}.txt").write_text(texto + "\n", encoding="utf-8")
    return wav


def duracao(wav: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(wav)],
        check=True, capture_output=True, text=True,
    )
    return float(out.stdout.strip())


def concat_com_fade(nomes: list[str], destino: str, ref_nomes: list[str]) -> None:
    entradas = []
    for n in nomes:
        entradas += ["-i", str(TMP / f"{n}.wav")]
    # concat simples (clipes gerados pelo TTS ja terminam em silencio curto)
    cadeia = "".join(f"[{i}:a]" for i in range(len(nomes))) + f"concat=n={len(nomes)}:v=0:a=1[a]"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *entradas, "-filter_complex", cadeia,
         "-map", "[a]", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(AUDIO / destino)],
        check=True,
    )
    texto = " ".join((REFS / f"{r}.txt").read_text(encoding="utf-8").strip() for r in ref_nomes)
    (REFS / destino.replace(".wav", ".txt")).write_text(texto + "\n", encoding="utf-8")


async def main() -> None:
    wavs = {}
    for nome, (voz, texto) in TEXTOS.items():
        wavs[nome] = await gerar(nome, voz, texto)
        print(f"{nome}: {duracao(wavs[nome]):.2f}s ({voz})")

    # arquivos canonicos do benchmark
    for nome in ("10s", "30s", "60s", "technical", "spontaneous"):
        subprocess.run(["cp", str(wavs[nome]), str(AUDIO / f"{nome}.wav")], check=True)

    concat_com_fade(["technical", "spontaneous", "long_a"], "05min.wav",
                    ["technical", "spontaneous", "long_a"])
    concat_com_fade(["technical", "spontaneous", "long_a", "long_b", "long_c"], "10min.wav",
                    ["technical", "spontaneous", "long_a", "long_b", "long_c"])

    # noisy: 30s + ruido rosa moderado
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(AUDIO / "30s.wav"),
         "-f", "lavfi", "-i", "anoisesrc=d=60:c=pink:a=0.12:r=16000",
         "-filter_complex", "[1:a]atrim=0:60,volume=0.35[n];[0:a][n]amix=inputs=2:duration=first,alimiter=limit=0.95[a]",
         "-map", "[a]", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(AUDIO / "noisy.wav")],
        check=True,
    )
    (REFS / "noisy.txt").write_text((REFS / "30s.txt").read_text(encoding="utf-8"), encoding="utf-8")
    print("noisy: ok (base 30s + ruido rosa)")
    for f in sorted(AUDIO.glob("*.wav")):
        print(f"audio/{f.name}: {duracao(f):.2f}s")


if __name__ == "__main__":
    asyncio.run(main())
