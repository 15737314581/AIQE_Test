"""本地启动入口：在 backend 目录执行 python run.py（自动切到 .venv 环境）。"""

import os
import sys
from copy import deepcopy
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / ".venv" / "bin" / "python"
LOG_DIR = BASE_DIR / "log"


def _use_venv() -> None:
    """当前解释器不是项目虚拟环境时，自动用 .venv 重新执行本脚本。"""
    if not VENV_PYTHON.exists():
        return
    # 用 sys.prefix 判断（两个解释器可能指向同一个真实二进制，比较路径会误判）
    if Path(sys.prefix).resolve() == (BASE_DIR / ".venv").resolve():
        return
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), *sys.argv])


def _create_log_file() -> Path:
    """每次启动在 backend/log 下新建按日期时间命名的 txt 日志文件。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    return LOG_DIR / f"{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.txt"


def _build_log_config(log_file: Path) -> dict:
    """在 uvicorn 默认控制台日志基础上，追加启动日志与访问日志的文件输出。"""
    from uvicorn.config import LOGGING_CONFIG

    config = deepcopy(LOGGING_CONFIG)
    config["formatters"]["file"] = {
        "()": "uvicorn.logging.DefaultFormatter",
        "fmt": "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        "use_colors": False,
    }
    config["handlers"]["file"] = {
        "class": "logging.FileHandler",
        "formatter": "file",
        "filename": str(log_file),
        "encoding": "utf-8",
    }
    # uvicorn.error 会向父 logger uvicorn 传播，只需给这两个 logger 加文件输出
    for logger_name in ("uvicorn", "uvicorn.access"):
        config["loggers"][logger_name]["handlers"].append("file")

    # 应用自身 logger（app.*）通过根 logger 传播，同样写入同一文件
    config["root"] = {"handlers": ["file"], "level": "INFO"}
    return config


def main() -> None:
    _use_venv()

    # 保证无论从哪个目录执行，都能以 backend 为工作目录导入 app
    os.chdir(BASE_DIR)
    sys.path.insert(0, str(BASE_DIR))

    import uvicorn

    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "8000"))
    reload_enabled = os.getenv("APP_RELOAD", "true").lower() not in ("0", "false", "no")

    log_file = _create_log_file()
    print(f"AIQE 后端服务启动：http://{host}:{port}    接口文档：http://{host}:{port}/docs")
    print(f"日志文件：{log_file}")
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload_enabled,
        log_config=_build_log_config(log_file),
    )


if __name__ == "__main__":
    main()
