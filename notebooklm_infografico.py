#!/usr/bin/env python3
"""
Le links.txt e para cada tema (#):
  - Cria um notebook no NotebookLM
  - Adiciona os links como fontes
  - Gera um audio por linha "Audio N - Foco" com o foco indicado
  - Faz o download de cada audio gerado

Formato de links.txt:
  # Nome do Tema
  Audio 1 - Focando em integracao
  Audio 2 - Focando em melhores praticas
  https://link1.com
  https://link2.com
"""

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

# Força UTF-8 no terminal Windows
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

_ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}

# ─────────────────────────────────────────────
# CONFIGURAÇÃO DE AUDIO
# ─────────────────────────────────────────────

AUDIO_FORMAT    = "brief"   # deep-dive | brief | critique | debate
AUDIO_LENGTH    = "short"   # short | default | long
AUDIO_LANGUAGE  = "en"      # en = ingles

SOURCE_TIMEOUT   = 180    # segundos por fonte
ARTIFACT_TIMEOUT = 1200   # segundos por audio (20 min)
AUDIO_DELAY      = 60     # segundos de espera entre geracoes consecutivas (evita rate limit)
AUDIO_RETRIES    = 3      # tentativas em caso de rate limit

LINKS_FILE = Path("Links.txt")
OUTPUT_DIR = Path("audios")   # pasta onde os .mp3 serao salvos

# ─────────────────────────────────────────────


@dataclass
class AudioTask:
    number: int
    focus: str


@dataclass
class Tema:
    name: str
    audios: list[AudioTask] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)


# ═════════════════════════════════════════════
# PARSING DO LINKS.TXT
# ═════════════════════════════════════════════

def parse_links_file(path: Path) -> list[Tema]:
    if not path.exists():
        print(f"[ERRO] Arquivo nao encontrado: {path.resolve()}")
        sys.exit(1)

    temas: list[Tema] = []
    current: Tema | None = None

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue

        if line.startswith("#"):
            current = Tema(name=line.lstrip("#").strip())
            temas.append(current)

        elif re.match(r"^[Aa]udio\s+\d+", line) and current is not None:
            # "Audio 1 - Focando em integracao"
            match = re.match(r"^[Aa]udio\s+(\d+)\s*[-–]?\s*(.*)", line)
            number = int(match.group(1)) if match else len(current.audios) + 1
            focus  = match.group(2).strip() if match else line
            current.audios.append(AudioTask(number=number, focus=focus))

        elif line.startswith("http") and current is not None:
            current.urls.append(line)

    return temas


# ═════════════════════════════════════════════
# HELPERS CLI
# ═════════════════════════════════════════════

def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print(f"    $ {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True, env=_ENV, encoding="utf-8")
    if check and result.returncode not in (0, 2):
        print(f"    [ERRO] {result.stdout.strip() or result.stderr.strip()}")
        sys.exit(1)
    return result


def run_json(cmd: list[str]) -> dict:
    result = run(cmd + ["--json"])
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        print(f"    [ERRO] Resposta inesperada: {result.stdout!r}")
        sys.exit(1)


def gerar_audio(cmd_base: list[str]) -> dict:
    """Dispara generate audio com retry em caso de rate limit."""
    delay = AUDIO_DELAY
    for tentativa in range(1, AUDIO_RETRIES + 1):
        result = run(cmd_base + ["--json"], check=False)
        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            print(f"    [ERRO] Resposta inesperada: {result.stdout!r}")
            sys.exit(1)

        if data.get("error") and "RATE" in str(data.get("code", "")).upper():
            if tentativa < AUDIO_RETRIES:
                print(f"    [RATE LIMIT] Tentativa {tentativa}/{AUDIO_RETRIES}. Aguardando {delay}s...")
                time.sleep(delay)
                delay *= 2  # backoff exponencial
                continue
            else:
                print(f"    [RATE LIMIT] Todas as tentativas esgotadas.")
                return data

        if result.returncode not in (0, 2):
            print(f"    [ERRO] {result.stdout.strip() or result.stderr.strip()}")
            sys.exit(1)

        return data

    return {}


def extract_id(data: dict, *paths: str) -> str:
    for path in paths:
        node = data
        for key in path.split("."):
            node = node.get(key) if isinstance(node, dict) else None
        if node:
            return str(node)
    print(f"    [ERRO] ID nao encontrado em: {data}")
    sys.exit(1)


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "_", text)
    return text[:50]


def banner(msg: str, level: int = 1) -> None:
    if level == 1:
        print(f"\n{'='*60}\n  {msg}\n{'='*60}")
    else:
        print(f"\n  {'-'*56}\n  {msg}\n  {'-'*56}")


# ═════════════════════════════════════════════
# PROCESSAMENTO DE UM TEMA
# ═════════════════════════════════════════════

def processar_tema(tema: Tema, output_dir: Path) -> dict:
    banner(f"TEMA: {tema.name}", level=1)
    print(f"  Fontes:  {len(tema.urls)}")
    print(f"  Audios:  {len(tema.audios)}")
    for a in tema.audios:
        print(f"    Audio {a.number}: {a.focus}")

    resultado = {"tema": tema.name, "notebook_id": None, "audios": []}

    # 1. Criar notebook
    banner(f"[{tema.name}] 1. Criando notebook", level=2)
    notebook_title = f"Audio: {tema.name}"
    data = run_json(["notebooklm", "create", notebook_title])
    notebook_id = extract_id(data, "notebook.id", "id")
    resultado["notebook_id"] = notebook_id
    print(f"    Notebook ID: {notebook_id}")

    # 2. Adicionar fontes
    banner(f"[{tema.name}] 2. Adicionando {len(tema.urls)} fonte(s)", level=2)
    source_ids: list[str] = []
    for url in tema.urls:
        print(f"\n    Adicionando: {url}")
        data = run_json(["notebooklm", "source", "add", url, "--notebook", notebook_id])
        source_id = extract_id(data, "source.id", "source_id", "id")
        source_ids.append(source_id)
        title = (data.get("source") or {}).get("title", "?")
        print(f"    OK: {title}")

    # 3. Aguardar fontes
    banner(f"[{tema.name}] 3. Aguardando processamento das fontes", level=2)
    for source_id in source_ids:
        print(f"\n    Aguardando {source_id[:12]}...  (timeout: {SOURCE_TIMEOUT}s)")
        result = run(
            ["notebooklm", "source", "wait", source_id,
             "-n", notebook_id, "--timeout", str(SOURCE_TIMEOUT)],
            check=False,
        )
        if result.returncode == 0:
            print("    Fonte pronta!")
        elif result.returncode == 2:
            print("    Timeout — continuando mesmo assim.")
        else:
            print(f"    Aviso: returncode={result.returncode}.")
    print("\n    Todas as fontes processadas.")

    # 4. Gerar e baixar cada audio (opcional — pula se nao houver linhas "Audio N")
    if not tema.audios:
        banner(f"[{tema.name}] Notebook criado sem audios", level=2)
        print("    Nenhuma linha 'Audio N' definida — notebook disponivel no NotebookLM.")
        return resultado

    for idx, audio_task in enumerate(tema.audios):
        banner(
            f"[{tema.name}] Audio {audio_task.number}: {audio_task.focus}",
            level=2,
        )

        if idx > 0:
            print(f"    Aguardando {AUDIO_DELAY}s antes da proxima geracao (rate limit)...")
            time.sleep(AUDIO_DELAY)

        instructions = (
            f"Create a brief audio summary in English focused on: {audio_task.focus}. "
            f"Topic: {tema.name}. Be concise and objective."
        )

        print(f"    Formato:      {AUDIO_FORMAT}")
        print(f"    Duracao:      {AUDIO_LENGTH}")
        print(f"    Idioma:       {AUDIO_LANGUAGE}")
        print(f"    Instrucoes:   {instructions}")

        # Gerar (com retry em rate limit)
        data = gerar_audio(
            [
                "notebooklm", "generate", "audio", instructions,
                "--notebook", notebook_id,
                "--format", AUDIO_FORMAT,
                "--length", AUDIO_LENGTH,
                "--language", AUDIO_LANGUAGE,
            ]
        )

        if data.get("error"):
            print(f"    [ERRO] Geracao falhou: {data.get('message', data)}")
            resultado["audios"].append({"number": audio_task.number, "focus": audio_task.focus, "status": "erro_geracao"})
            continue
        artifact_id = extract_id(data, "artifact.id", "task_id", "artifact_id", "id")
        print(f"    Artifact ID: {artifact_id}  |  Status: {data.get('status', '?')}")

        # Aguardar
        print(f"    Aguardando conclusao...  (timeout: {ARTIFACT_TIMEOUT}s)")
        result = run(
            ["notebooklm", "artifact", "wait", artifact_id,
             "-n", notebook_id, "--timeout", str(ARTIFACT_TIMEOUT)],
            check=False,
        )

        if result.returncode not in (0,):
            status = "timeout" if result.returncode == 2 else "erro"
            print(f"    [{status.upper()}] Audio {audio_task.number} nao concluido.")
            print(f"    Para baixar manualmente:")
            slug = slugify(tema.name)
            print(f"    notebooklm download audio audios/audio_{slug}_{audio_task.number}.mp3 -a {artifact_id} -n {notebook_id}")
            resultado["audios"].append({"number": audio_task.number, "focus": audio_task.focus, "status": status, "artifact_id": artifact_id})
            continue

        # Download
        slug = slugify(tema.name)
        mp3 = output_dir / f"audio_{slug}_{audio_task.number}.mp3"
        print(f"    Baixando -> {mp3}")
        run(
            ["notebooklm", "download", "audio", str(mp3),
             "-a", artifact_id, "-n", notebook_id]
        )

        if mp3.exists():
            size_kb = mp3.stat().st_size / 1024
            print(f"    Download concluido!  {mp3.name}  ({size_kb:.1f} KB)")
            resultado["audios"].append({"number": audio_task.number, "focus": audio_task.focus, "status": "ok", "file": str(mp3.resolve()), "size_kb": size_kb})
        else:
            print(f"    [AVISO] Arquivo nao encontrado apos download.")
            resultado["audios"].append({"number": audio_task.number, "focus": audio_task.focus, "status": "download_falhou", "artifact_id": artifact_id})

    return resultado


# ═════════════════════════════════════════════
# MAIN
# ═════════════════════════════════════════════

banner("Gerador de Audios em Lote - NotebookLM", level=1)
print(f"  Arquivo: {LINKS_FILE.resolve()}")
print(f"  Saida:   {OUTPUT_DIR.resolve()}")
print(f"  Config:  formato={AUDIO_FORMAT}  duracao={AUDIO_LENGTH}  idioma={AUDIO_LANGUAGE}")

# Verifica autenticação antes de qualquer operação
print("\n  Verificando autenticacao...")
_auth = run(["notebooklm", "auth", "check", "--test", "--json"], check=False)
try:
    _auth_data = json.loads(_auth.stdout)
    _ok = _auth_data.get("checks", {}).get("token_fetch") is True
except Exception:
    _ok = False

if not _ok:
    print("\n  [ERRO] Autenticacao invalida ou expirada.")
    print("  Execute no host Windows (fora do Docker):")
    print("    notebooklm login")
    print("    copy %USERPROFILE%\\.notebooklm\\storage_state.json .\\auth\\")
    print("  Depois rode novamente:  docker compose run --rm notebooklm")
    sys.exit(1)

print("  Autenticacao OK!\n")

temas = parse_links_file(LINKS_FILE)

if not temas:
    print("\n[ERRO] Nenhum tema encontrado em links.txt")
    sys.exit(1)

print(f"\n  Temas encontrados: {len(temas)}")
for t in temas:
    print(f"    [{len(t.urls)} fonte(s), {len(t.audios)} audio(s)] {t.name}")

    if not t.urls:
        print(f"      [AVISO] Tema sem links — sera ignorado.")
    if not t.audios:
        print(f"      [INFO]  Sem linhas 'Audio N' — notebook sera criado sem audio.")

OUTPUT_DIR.mkdir(exist_ok=True)

resultados = []
for tema in temas:
    if not tema.urls:
        print(f"\n[PULANDO] '{tema.name}' — sem links.")
        continue

    res = processar_tema(tema, OUTPUT_DIR)
    resultados.append(res)

# ─── Resumo geral ────────────────────────────

banner("RESUMO FINAL", level=1)
total_audios = sum(len(r["audios"]) for r in resultados)
ok = sum(1 for r in resultados for a in r["audios"] if a["status"] == "ok")

print(f"  Temas processados: {len(resultados)}")
print(f"  Audios gerados:    {ok} / {total_audios}")
print()

for res in resultados:
    print(f"  {res['tema']}  (notebook: {res['notebook_id']})")
    for a in res["audios"]:
        icon = "OK" if a["status"] == "ok" else "!!"
        detail = a.get("file", a.get("artifact_id", ""))
        print(f"    [{icon}] Audio {a['number']} - {a['focus']}")
        if a["status"] == "ok":
            print(f"           {detail}  ({a.get('size_kb', 0):.1f} KB)")
        else:
            print(f"           status={a['status']}  artifact={detail}")

print()
