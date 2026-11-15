"""本地启动入口：在 backend 目录执行 python run.py（自动切到 .venv 环境）。"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / ".venv" / "bin" / "python"


def _use_venv() -> None:
    """当前解释器不是项目虚拟环境时，自动用 .venv 重新执行本脚本。"""
    if not VENV_PYTHON.exists():
        return
    # 用 sys.prefix 判断（两个解释器可能指向同一个真实二进制，比较路径会误判）
    if Path(sys.prefix).resolve() == (BASE_DIR / ".venv").resolve():
        return
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), *sys.argv])


def main() -> None:
    _use_venv()

    # 保证无论从哪个目录执行，都能以 backend 为工作目录导入 app
    os.chdir(BASE_DIR)
    sys.path.insert(0, str(BASE_DIR))

    import uvicorn

    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "8000"))
    reload_enabled = os.getenv("APP_RELOAD", "true").lower() not in ("0", "false", "no")

    print(f"AIQE 后端服务启动：http://{host}:{port}    接口文档：http://{host}:{port}/docs")
    uvicorn.run("app.main:app", host=host, port=port, reload=reload_enabled)


if __name__ == "__main__":
    main()
