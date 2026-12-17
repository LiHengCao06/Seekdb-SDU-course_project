"""Start integrated library using the existing core and lab3 virtual environments."""
import os
import sys
from pathlib import Path

def configure():
    lab = Path.home() / "seekdb-labs/lab3/.venv/lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    if lab.is_dir():
        sys.path.append(str(lab))
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    for key, module in {"CATALOG": "services.catalog_adapter", "LOANS": "services.loan_adapter",
                        "SEARCH": "search.adapter"}.items():
        os.environ.setdefault(f"LIBRARY_{key}_FACTORY", f"backend.app.{module}:build")
    os.environ["LIBRARY_INTEGRATION_MODE"] = "plugins"


if __name__ == "__main__":
    configure()
    from .manage import main
    main()
