# Wheatley

A Discord Bot currently in Beta.

## Requirements

- [Python](https://www.python.org/downloads/) 3.5.3 or higher
- [discord.py](https://pypi.org/project/discord.py/) 1.3.2 or higher
- [configparser](https://pypi.org/project/configparser/)
- Ollama/Lm studio (https://ollama.com/download or https://lmstudio.ai/download) lm studio has been not tested yet.

## Configuration

This assumes that [you set up a discord application](https://discordapp.com/developers/applications) and you generated a token for it.
Once you have that token, simply put it in a `config.ini` at the root of the project folder.
It shoud looks like this:

```ini
[Credentials]
token=<YourTokenHere>
```

See `config-exemple.ini` for reference.

## Run

Simply execute the following command from the root folder:
`python wheatley`


WIP
