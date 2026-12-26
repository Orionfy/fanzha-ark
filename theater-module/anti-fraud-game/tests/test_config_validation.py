"""配置校验回归：非法环境变量必须在启动阶段明确失败，而不是静默回退默认值。

背景（第六轮 P4 实测问题）：RATE_LIMIT_PER_MINUTE=not-a-number 时进程正常启动并使用默认 600，
生产环境中的配置拼写错误会被静默接受，监控无法察觉。

修复：config._int/_bool 对非法值/越界值抛出带变量名的 ValueError（进程启动失败）。
"""

import os
import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def _run_import(extra_env: dict[str, str]) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.pop("RATE_LIMIT_PER_MINUTE", None)
    env.pop("TRUST_PROXY_HEADERS", None)
    env.pop("PORT", None)
    env.update(extra_env)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([PYTHON, "-c", "import config; print('imported')"],
                          cwd=str(APP_DIR), env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)


def test_invalid_int_env_fails_fast_with_variable_name():
    result = _run_import({"RATE_LIMIT_PER_MINUTE": "not-a-number"})
    assert result.returncode != 0
    assert "RATE_LIMIT_PER_MINUTE" in result.stderr
    assert "整数" in result.stderr


def test_out_of_range_int_env_fails_fast():
    result = _run_import({"PORT": "99999"})
    assert result.returncode != 0
    assert "PORT" in result.stderr


def test_invalid_bool_env_fails_fast():
    result = _run_import({"TRUST_PROXY_HEADERS": "maybe"})
    assert result.returncode != 0
    assert "TRUST_PROXY_HEADERS" in result.stderr


def test_valid_env_still_starts():
    result = _run_import({"RATE_LIMIT_PER_MINUTE": "300", "TRUST_PROXY_HEADERS": "1", "PORT": "8000"})
    assert result.returncode == 0, result.stderr
    assert "imported" in result.stdout
