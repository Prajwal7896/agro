
from backend.main import app

seen = set()

def inspect(application, prefix=""):
    if id(application) in seen:
        return
    seen.add(id(application))

    for route in getattr(application, "routes", []):
        path = prefix + getattr(route, "path", "")
        methods = getattr(route, "methods", None)

        if methods:
            print(f"{','.join(sorted(methods)):<24} {path}")

        child = getattr(route, "app", None)
        if child is not None and hasattr(child, "routes"):
            inspect(child, path)

print("Application type:", type(app).__name__)
print("Registered routes:")
inspect(app)
