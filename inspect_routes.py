from backend.main import app

for route in app.routes:
    methods = getattr(route, "methods", None)
    path = getattr(route, "path", None)

    if methods and path:
        print(f"{','.join(sorted(methods)):24} {path}")

    child = getattr(route, "app", None)
    if child is not None and hasattr(child, "routes"):
        for subroute in child.routes:
            submethods = getattr(subroute, "methods", None)
            subpath = getattr(subroute, "path", None)
            if submethods and subpath:
                print(f"{','.join(sorted(submethods)):24} {path}{subpath}")
