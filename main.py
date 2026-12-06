from fastapi import FastAPI

from routers import health, links, redirect

app = FastAPI(title="URL Shortener")
app.include_router(health.router)
app.include_router(links.router)

# Must be included last: "/{code}" matches any single-segment path, so every
# fixed single-segment route (like /health) has to be registered before it.
app.include_router(redirect.router)
