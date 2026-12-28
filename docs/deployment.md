# Deployment

| | Main copy | Backup copy |
|---|---|---|
| Address | https://gridwise-energy-intelligence.streamlit.app/ | https://gridwise-6tc5.onrender.com |
| Host | Streamlit Community Cloud | Render, free plan, Singapore |
| When idle | Sleeps after 12 hours. A visitor presses a button to wake it | Sleeps after 15 minutes. Wakes by itself in about a minute |
| Updates | From `main` on GitHub | Manual deploy |
| Tesseract | `packages.txt` | In the Docker image |
| Browser walk-through, 28 Dec 2026 | 45 s | 70 s |

Streamlit was made the main copy because it stays awake much longer, was faster in the same test, and has the clearer address. The timing is from one run each, so treat it as a rough guide. Both passed every step.

Sources, checked December 2026: [Streamlit app sleep](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app), [Render free tier](https://render.com/docs/free).

## Streamlit Community Cloud

Repository `meenakshi2776/gridwise-energy-intelligence`, branch `main`, main file `app/main.py`, Python 3.13. `requirements.txt` and `packages.txt` are picked up automatically. No secrets are needed.

## Render

`render.yaml` describes the Docker service. The health check is `/_stcore/health`.

To update it, open the service in Render and choose **Manual Deploy > Deploy latest commit**. Pushes did not start a deploy when this was set up. Render needs its GitHub app connected to the repository for that.

## Checking both

The *Live check* workflow opens both addresses in a clean browser, reads a photographed specimen bill and visits every page. It runs weekly and on request.

## Docker

```bash
docker build -t gridwise .
docker run --rm -p 8501:8501 gridwise
```

## Limits

- Neither host keeps data. A restart ends open sessions, so users should download what they want to keep.
- Processing power is limited, so reading a photo can be slow.
- Streamlit needs a WebSocket connection. On a network that blocks those, the page stays on its loading outline.
- Render's free hours are shared by all services in the workspace. In a full walk-through the app peaked at about 336 MB of its 512 MB.
