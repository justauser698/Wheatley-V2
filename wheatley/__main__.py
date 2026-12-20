import wheatley
import configparser
import json
import logging
import shutil
import subprocess
import sys
import urllib.request

# Logging Configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s:%(levelname)s:%(name)s: %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(filename='wheatley.log', encoding='utf-8', mode='a'),
    ],
)
logging.getLogger('discord').setLevel(logging.INFO)


def get_ollama_models(ai_base_url):
    """Get every locally installed Ollama model."""
    server_url = ai_base_url.rstrip("/")
    if server_url.endswith("/v1"):
        server_url = server_url[:-3]
    request = urllib.request.Request(server_url + "/api/tags")
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.loads(response.read().decode("utf-8"))
    try:
        models = [model["name"] for model in data["models"]]
    except (KeyError, TypeError) as error:
        raise ValueError("Ollama returned an unexpected model list") from error
    if not models:
        raise ValueError("Ollama has no models installed. Download one with `ollama pull <model>`.")
    return models


def choose_ollama_model(models):
    """Show an arrow-key model picker on Windows."""
    selected = 0

    if sys.platform != "win32":
        print("Installed Ollama models:")
        for index, name in enumerate(models, start=1):
            print(f"{index}. {name}")
        choice = input(f"Choose a model [1-{len(models)}] ({selected + 1}): ").strip()
        return models[int(choice) - 1] if choice else models[selected]

    import msvcrt

    while True:
        print("\033[2J\033[H", end="")
        print("Choose an Ollama model (Up/Down, Enter to select, Esc to cancel):\n")
        for index, name in enumerate(models):
            marker = " > " if index == selected else "   "
            print(f"{marker}{name}")

        key = msvcrt.getwch()
        if key in ("\x00", "\xe0"):
            key = msvcrt.getwch()
            if key == "H":
                selected = (selected - 1) % len(models)
            elif key == "P":
                selected = (selected + 1) % len(models)
        elif key in ("\r", "\n"):
            return models[selected]
        elif key == "\x1b":
            raise KeyboardInterrupt("Model selection cancelled")


def start_hidden_ollama_model(model):
    """Keep the selected model loaded in a hidden `ollama run` process."""
    ollama = shutil.which("ollama")
    if not ollama:
        raise RuntimeError("Could not find `ollama` on PATH. Install Ollama and restart this terminal.")
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    logging.info("Warming up Ollama model '%s' with a test prompt", model)
    try:
        result = subprocess.run(
            [ollama, "run", model, "hi"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=600,
            creationflags=creation_flags,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("Ollama model did not finish its startup test within 10 minutes.") from error
    if result.returncode != 0:
        raise RuntimeError(
            f"Ollama model startup test failed with exit code {result.returncode}."
        )
    logging.info("Ollama model '%s' responded to the startup test", model)

    process = subprocess.Popen(
        [ollama, "run", model],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
        creationflags=creation_flags,
    )
    return process


def stop_hidden_ollama_model(process):
    """Stop the helper process when the bot exits."""
    if process is None:
        return
    if process.stdin:
        try:
            process.stdin.close()
        except OSError:
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


# Get config
config = configparser.ConfigParser()
config.read('config.ini')
token = config['Credentials']['token']
ai_base_url = config.get('AI', 'base_url', fallback='http://localhost:11434/v1')
ai_provider = config.get('AI', 'provider', fallback='ollama').lower()
google_api_key = config.get('Google', 'api_key', fallback='').strip()
google_search_engine_id = config.get('Google', 'search_engine_id', fallback='').strip()

ollama_process = None
try:
    if ai_provider == 'ollama':
        try:
            installed_models = get_ollama_models(ai_base_url)
        except (OSError, ValueError, json.JSONDecodeError) as error:
            raise SystemExit(f"Could not list Ollama models: {error}") from error
        ai_model = choose_ollama_model(installed_models)
        logging.info("Selected Ollama model: %s", ai_model)
        try:
            ollama_process = start_hidden_ollama_model(ai_model)
        except (OSError, RuntimeError) as error:
            raise SystemExit(f"Could not start Ollama model: {error}") from error
        logging.info("Started hidden `ollama run %s` process (PID %s)", ai_model, ollama_process.pid)
    elif ai_provider != 'lmstudio':
        raise SystemExit("AI provider must be 'ollama' or 'lmstudio' in config.ini.")

    # Start the bot
    intents = wheatley.discord.Intents.default()
    intents.members = True
    intents.message_content = True
    client = wheatley.Wheatley(
        intents=intents,
        ai_base_url=ai_base_url,
        ai_model=ai_model,
        ai_provider=ai_provider,
        google_api_key=google_api_key,
        google_search_engine_id=google_search_engine_id,
    )
    client.run(token)
finally:
    stop_hidden_ollama_model(ollama_process)
    if ollama_process is not None:
        logging.info("Stopped hidden Ollama process")
