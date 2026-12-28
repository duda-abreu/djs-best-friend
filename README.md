# DJ's Best Friend

Ferramenta pessoal para pesquisar faixas, ouvir prévias, ver BPM e preparar referências para sets de DJ, com uma interface inspirada em aparelhos de som dos anos 2000.

**Versão online:** https://duda-abreu.github.io/djs-best-friend/ (busca + prévia oficial de 30s, sem download)

## Duas versões

| | Online (GitHub Pages) | Local (FastAPI) |
|---|---|---|
| Busca de músicas | iTunes Search API | Spotify e YouTube |
| Ouvir prévia | prévia oficial de 30s | prévia do Spotify ou embed do YouTube |
| Faixa completa | link pro Apple Music | download pessoal via spotdl / yt-dlp |
| BPM e tom | só nas faixas em alta | em todas as faixas |
| "Combina com" | entre as faixas em alta | em alta e músicas baixadas |
| "Em alta essa semana" | sim, atualizada toda sexta pelo GitHub Actions | playlists editoriais de house e techno do Deezer, ao vivo |
| Histórico de downloads | não | sim, com opção de excluir |
| Precisa de chaves de API | não | sim |

A versão online é 100% estática (pasta [`docs/`](docs)) e só usa fontes que permitem esse uso. O download fica somente na versão local porque depende de ferramentas instaladas na sua máquina e é de uso pessoal.

## Recursos (versão local)

- Busca por música ou artista no Spotify ou YouTube, com 10, 20 ou 50 resultados.
- Prévia antes de baixar.
- Duração, BPM e tom (código Camelot) em cada resultado, calculados com `librosa` em cima da prévia oficial de 30s do Deezer, ou de um trecho do áudio do YouTube quando a faixa não está lá.
- "Combina com": a partir de uma faixa, mostra as que estão em alta ou já baixadas com BPM a até 6% de distância. O tom entra como bônus na ordem, sem excluir ninguém.
- Ordenar por BPM ou tom e filtrar por faixa de BPM, em qualquer lista.
- BPM e tom gravados nas tags do arquivo baixado (MP3 e M4A).
- Download em M4A original (sem converter) ou MP3 320 kbps. O áudio vem sempre do YouTube, que entrega cerca de 128 kbps, então o MP3 320 é só uma conversão: serve pra compatibilidade, não melhora o som.
- "Em alta essa semana": faixas que entraram nos últimos 45 dias nas playlists editoriais do Deezer (Fresh House, Tech House, Melodic Techno, Techno Tunnel), ordenadas por popularidade e ligadas às faixas do Spotify. Automático, pela API pública do Deezer, sem chave. Se o Deezer falhar, cai pro Last.fm e depois pra uma lista fixa.
- Painel "tocando agora" com progresso do download.
- Histórico local com total de músicas, GB e últimos 7 dias, com exclusão de arquivos. Músicas apagadas direto da pasta saem do histórico sozinhas, e dá pra apagar automaticamente as mais antigas (`AUTO_DELETE_DAYS`).
- Login opcional com Spotify (PKCE, sem client secret no navegador).

## Como funciona

```
navegador ──> FastAPI ──> Spotify API / Last.fm / YouTube
                 │
                 └──> jobs em background ──> spotdl / yt-dlp + ffmpeg ──> downloads/
```

- `app/services/spotify_search.py`: busca e lógica do "em alta" (Deezer, depois Last.fm, depois lista fixa).
- `app/services/deezer_service.py`: lê as playlists editoriais do Deezer (cache de 1h).
- `app/services/lastfm_service.py`: tags e top tracks do Last.fm (fallback).
- `app/services/analysis_service.py`: estimativa de BPM e tom, com cache em `downloads/analysis.json`.
- `app/services/tag_service.py`: grava BPM e tom no arquivo.
- `app/services/jobs.py`: fila de downloads com timeout.
- `app/services/history_service.py`: histórico em `downloads/history.json`.
- `app/static/` e `app/templates/`: interface.

## Rodar localmente

Requer Python 3.11+, [FFmpeg](https://ffmpeg.org/) no PATH e chaves próprias:

- **Spotify:** crie um app em https://developer.spotify.com/dashboard e cadastre `http://127.0.0.1:8000/callback` como Redirect URI.
- **Last.fm:** crie uma chave grátis em https://www.last.fm/api/account/create.

Na primeira vez, rode:

```powershell
.\run.ps1
```

Ele cria o `.venv`, instala as dependências e cria o `.env` a partir do `.env.example`. Preencha o `.env` com suas chaves (o arquivo não vai pro Git):

```env
SPOTIFY_CLIENT_ID=
SPOTIFY_CLIENT_SECRET=
LASTFM_API_KEY=
```

Rode `.\run.ps1` de novo e acesse `http://127.0.0.1:8000`. A cada início ele:

- reinstala as dependências se o `requirements.txt` mudou;
- atualiza o `yt-dlp` uma vez por dia, porque ele para de funcionar quando o YouTube muda;
- avisa se o FFmpeg não estiver no PATH.

> Se for instalar algo na mão, use `python -m pip` em vez de só `pip`. Ferramentas que interceptam o comando `pip` (como o Safety CLI) podem travar a instalação.

### Variáveis opcionais

| Variável | Padrão | Para quê |
|---|---|---|
| `SPOTIFY_REDIRECT_URI` | `http://127.0.0.1:8000/callback` | login com Spotify |
| `DOWNLOAD_DIR` | `downloads` | onde os arquivos ficam |
| `RATE_LIMIT_PER_MINUTE` | `6` | downloads por minuto por IP |
| `AUTO_DELETE_DAYS` | `0` | apaga sozinho as músicas baixadas há mais de N dias (0 = nunca) |
| `BASIC_AUTH_USER` / `BASIC_AUTH_PASSWORD` | vazio | senha HTTP Basic, obrigatória se expuser o app fora do seu computador |

O `Dockerfile` serve para rodar em um servidor **privado**. Se hospedar em qualquer endereço acessível pela internet, defina `BASIC_AUTH_USER` e `BASIC_AUTH_PASSWORD`.

## Publicar a versão online no GitHub Pages

1. No repositório, abra **Settings > Pages**.
2. Em **Source**, escolha **Deploy from a branch**.
3. Selecione a branch `main` e a pasta `/docs`, e salve.
4. Após alguns minutos o site fica em `https://<usuario>.github.io/djs-best-friend/`.

O GitHub Pages só serve arquivos estáticos, então o backend Python não roda lá.

### Em alta na versão online

A página é estática, então o workflow [`update-trending.yml`](.github/workflows/update-trending.yml) roda `scripts/update_trending.py` toda sexta às 12h UTC. Ele lê as playlists do Deezer, liga cada faixa à iTunes Search API (capa, prévia, link), calcula o BPM e o tom em cima da prévia de 30s e grava `docs/trending.json`, que a página lê. Para atualizar na hora: aba **Actions > Atualiza em alta da semana > Run workflow**. Se o Deezer falhar, o workflow falha e a página continua com a última lista. O `docs/style.css`, o `docs/mix.js` e o `docs/favicon.svg` são cópias dos arquivos de `app/static/`; se mudar o visual do app, copie de novo (a checagem do CI avisa se esquecer).

## Automação e testes

- [`checks.yml`](.github/workflows/checks.yml): a cada push, instala as dependências, compila o código, roda os testes e confere se os arquivos do Pages estão iguais aos do app.
- [`dependabot.yml`](.github/dependabot.yml): uma vez por mês abre um PR com as dependências e actions atualizadas (o yt-dlp fica de fora porque o `run.ps1` já cuida dele). A checagem roda no PR, então dá pra fazer o merge se ficar verde.
- Testes locais:

```powershell
.venv\Scripts\python.exe -m pip install pytest
.venv\Scripts\python.exe -m pytest
```

## Limitações conhecidas

- **Spotify em modo de desenvolvimento:** apps novos não acessam `audio-features`, `artists/{id}/top-tracks` nem playlists de terceiros (como a "mint"), e a busca é limitada a 10 resultados por chamada. Por isso o BPM é calculado localmente.
- **"Em alta" via Deezer:** são playlists curadas por editores, não um ranking de vendas. O Beatport seria a fonte ideal, mas desde novembro de 2026 bloqueia acessos automáticos. Se o Deezer falhar, o app cai pro fallback do Last.fm (`tag.getTopTracks`, ranking de todos os tempos, com clássicos antigos misturados). Faixas que não existem no Spotify ficam de fora.
- **Correspondência de áudio:** o Spotify não fornece o áudio. O spotdl procura a faixa no YouTube Music, então pode vir uma versão diferente (remix, ao vivo).
- **BPM e tom são estimativas:** nos testes, o BPM ficou a até 1 BPM do oficial em 21 de 23 faixas. O tom é mais difícil: entre as faixas em que o app mostra o tom, perto de 6 em 10 saíram exatas, e quase todas as outras num tom vizinho ou relativo, que ainda combina. Faixas com pouca melodia ficam sem tom. Confira de ouvido.
- **APIs de terceiros** (Spotify, YouTube, Last.fm) mudam sem aviso, e os fallbacks podem quebrar.

## Aviso legal

Projeto independente, sem vínculo com Spotify, YouTube, Last.fm ou Apple. O download é para uso pessoal e apenas de conteúdo próprio, licenciado ou autorizado. Você é responsável por respeitar direitos autorais e os termos de uso de cada plataforma. Não use este projeto para redistribuir, vender ou hospedar áudio protegido.
