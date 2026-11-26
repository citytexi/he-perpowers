"""git을 부를 때 쓰는 환경. init, sync, lint, cli가 모두 이것을 쓴다."""
import os

# 훅이 내보내는 저장소 위치 변수. 남아 있으면 --root가 하위 폴더여도 git이 그 폴더를 최상위로 본다.
# GIT_INDEX_FILE은 남긴다. 상대 경로면 git이 작업 트리 최상위 기준으로 풀기 때문에 그대로 둔다.
# pre-commit 훅은 커밋할 임시 인덱스를 GIT_INDEX_FILE로 주므로, 빼면 SS-16이 훅에서 다른 변경을 본다.
# 객체 저장소 변수(GIT_OBJECT_DIRECTORY 등)도 같은 까닭으로 남긴다. 훅이 아직 들이지 않은 객체를 그것으로 읽는다.
GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_PREFIX", "GIT_COMMON_DIR")


def git_env():
    """git을 부를 환경: 훅이 내보낸 저장소 위치 변수를 빼고 대화형 프롬프트를 끈다."""
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV_DROP}
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env
