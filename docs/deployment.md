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

`render.yaml` describes the service. In Render, choose **New > Blueprint** and select the repository. Pushes to `main` deploy automatically. The health check is `/_stcore/health`. No environment variables are needed.

## Streamlit Community Cloud

Choose the repository, set the main file to `app/main.py` and Python to 3.13. `requirements.txt` and `packages.txt` are picked up automatically.

## Docker

```bash
docker build -t gridwise .
docker run --rm -p 8501:8501 gridwise
```

## Limits of the free plan

- The first visit after a quiet spell takes a minute or more.
- The processor share is small, so reading a photo can be slow.
- A restart ends open sessions. Nothing is stored on the server, so users should download data they want to keep.
- Free hours are shared by all services in the Render workspace.
