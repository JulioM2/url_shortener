from fastapi import FastAPI

from routers import links, redirect

app = FastAPI()
app.include_router(links.router)


@app.get("/hello")
def home():
    return {"hello": "world"}


# Must be included last: "/{code}" matches any single-segment path, so every
# fixed single-segment route has to be registered before it.
app.include_router(redirect.router)
