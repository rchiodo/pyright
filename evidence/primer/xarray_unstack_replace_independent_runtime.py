from pathlib import Path


here = Path(__file__).resolve().parent
source = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834"
    r"\files\xarray_unstack_replace_runtime.py"
)
namespace = {"__name__": "__main__", "__file__": str(here / "xarray_unstack_replace_runtime.py")}
exec(compile(source.read_text(encoding="utf-8"), str(source), "exec"), namespace)
