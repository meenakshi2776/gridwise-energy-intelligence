# Deployment

## Why Render

| | Render, free | Streamlit Community Cloud |
|---|---|---|
| Tesseract | In the Docker image | Through `packages.txt` |
| Region | Singapore available | United States only |
| Memory | 512 MB | Shared limits, which may change |
| When idle | Sleeps after 15 minutes, about a minute to wake | Hibernates when unused |
| Disk | Cleared on restart | Not guaranteed |

Both would work. Render was chosen for its Singapore region, which is closer to India, and because the Docker image is the same everywhere. In a full walk-through the app peaked at about 336 MB.

Sources, checked December 2026: [Render free tier](https://render.com/docs/free), [Streamlit Community Cloud limits](https://docs.streamlit.io/deploy/streamlit-community-cloud/status).

## Render

The app is live at https://gridwise-6tc5.onrender.com, deployed from the public repository as a Docker web service on the free plan.

**Updating it:** open the service in the Render dashboard and choose **Manual Deploy > Deploy latest commit**. Pushes did not start a deploy when this was set up. Render needs its GitHub app connected to the repository for that.

**Setting up another copy:** `render.yaml` describes the service. Choose **New > Blueprint** and select the repository. The health check is `/_stcore/health`. No environment variables are needed.

**Checking it:** the *Live check* workflow on GitHub opens the public address in a clean browser, reads a photographed specimen bill, and visits every page. It runs weekly and on request.

## Streamlit Community Cloud

Choose the repository, set the main file to `app/main.py` and Python to 3.13. `requirements.txt` and `packages.txt` are picked up automatically.

## Docker

```bash
docker build -t gridwise .
docker run --rm -p 8501:8501 gridwise
```

## Limits of the free plan

- The first visit after a quiet spell takes a minute or more.
- Streamlit needs a WebSocket connection. On a network that blocks those, the page stays on its loading outline.
- The processor share is small, so reading a photo can be slow.
- A restart ends open sessions. Nothing is stored on the server, so users should download data they want to keep.
- Free hours are shared by all services in the Render workspace.
