"""git을 부를 때 쓰는 환경. init, sync, lint, cli가 모두 이것을 쓴다."""
import os

# 훅이 내보내는 저장소 위치 변수. 남아 있으면 --root가 하위 폴더여도 git이 그 폴더를 최상위로 보거나,
# 다른 인덱스·객체 저장소(GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY 등)를 읽어 --root 저장소와 다른 답을 낸다.
GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_PREFIX", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_QUARANTINE_PATH")
# ssh가 암호·호스트 키 확인을 묻지 않게 한다(init의 ls-remote). 사용자가 정한 값은 그대로 둔다
_SSH_BATCH = "ssh -o BatchMode=yes"


def git_env():
    """git을 부를 환경: 훅이 내보낸 저장소 위치 변수를 빼고 대화형 프롬프트를 끈다."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV_DROP}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.setdefault("GIT_SSH_COMMAND", _SSH_BATCH)
    return env
