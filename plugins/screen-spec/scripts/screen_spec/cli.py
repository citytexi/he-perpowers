"""`screen-spec` 명령.

  screen-spec init --app <앱> --prefixes A,H [--root .] [--base-ref origin/develop]
                   [--commit-build] [--private-pages] [--mask-names]
                   [--impl-path <폴더>]... [--dry-run]
  screen-spec sync [--root .] [--dry-run] [--force]
  screen-spec check [--root .]
  screen-spec lint [--root .] [--base <ref>] [--notes]
  screen-spec render [--root .] [--screen <화면ID>]... [--check] [--format html-viewer]
  screen-spec map [--root .] [--check]
  screen-spec diff <화면ID> --from vX.Y.Z --to vX.Y.Z [--root .] [--check]
  screen-spec draft check <초안 폴더> [--root .]
  screen-spec draft bump <초안 폴더> [--root .]
  screen-spec draft progress <초안 폴더> [--root .]
  screen-spec save <초안 폴더> [--root .] [--check]
  screen-spec version
"""
import argparse
import subprocess
import sys
from pathlib import Path

from . import compat, diff_cmd, draft_cmd, draft_progress, init_cmd, lint, map_cmd, render, render_cmd, save_cmd, sync_cmd
from .gitenv import git_env


def find_root(given):
    if given:
        return Path(given).resolve()
    try:
        # lint와 같은 git 환경을 쓴다. 훅의 GIT_DIR 등이 남으면 하위 폴더를 최상위로 잘못 안다
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             env=git_env(), check=False, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return Path.cwd()
    if out.returncode == 0 and out.stdout.strip():
        return Path(out.stdout.strip())
    return Path.cwd()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="screen-spec")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="대상 저장소에 설정 파일과 폴더를 만든다")
    p_init.add_argument("--root")
    p_init.add_argument("--app", required=True)
    p_init.add_argument("--prefixes", required=True, help="쉼표로 구분, 예: A,H")
    p_init.add_argument("--base-ref", help="raw/ 변경 검사 기준. 기본은 원격 기본 브랜치")
    p_init.add_argument("--commit-build", action="store_true", help="build/screens/ 를 커밋한다")
    p_init.add_argument("--private-pages", action="store_true",
                        help="개인정보 페이지를 wiki/personal-private/ 에만 둔다")
    p_init.add_argument("--mask-names", action="store_true", help="실명을 역할 코드로 바꾼다")
    p_init.add_argument("--impl-path", action="append", default=[],
                        help="위키가 링크하면 안 되는 구현 문서 폴더. 여러 번 줄 수 있다")
    p_init.add_argument("--dry-run", action="store_true")

    p_sync = sub.add_parser("sync", help="위키 생성 파일을 현재 플러그인과 설정에 맞춘다")
    p_sync.add_argument("--root")
    p_sync.add_argument("--dry-run", action="store_true")
    p_sync.add_argument("--force", action="store_true",
                        help="사람이 고친 생성 파일도 덮어쓴다. HEAD에 커밋된 내용과 다르면 거부한다")

    p_check = sub.add_parser("check", help="플러그인과 대상 저장소의 버전 호환성을 검사한다")
    p_check.add_argument("--root")

    p_lint = sub.add_parser("lint", help="저장 규칙을 검사한다")
    p_lint.add_argument("--root")
    p_lint.add_argument("--base", help="raw/ 변경 검사 기준 ref. 없으면 설정의 lint.base_ref, 그것도 없으면 origin/HEAD")
    p_lint.add_argument("--notes", action="store_true", help="참고 수준(종료 코드에 세지 않음)도 출력한다")

    p_render = sub.add_parser("render", help="화면 모델을 build/screens/ 에 읽기 전용 산출물로 그린다")
    p_render.add_argument("--root")
    p_render.add_argument("--screen", action="append", help="이 화면 ID만 그린다. 여러 번 줄 수 있다. 목록과 삭제는 건너뛴다")
    p_render.add_argument("--check", action="store_true", help="쓰지 않고 달라질 파일이 있으면 종료 코드 1")
    p_render.add_argument("--format", choices=sorted(render.BACKENDS), default=render.DEFAULT_FORMAT)

    p_diff = sub.add_parser("diff", help="한 화면의 두 버전을 비교해 build/screens/ 에 비교 산출물을 쓴다")
    p_diff.add_argument("screen_id")
    p_diff.add_argument("--root")
    p_diff.add_argument("--from", dest="v_from", required=True, metavar="vX.Y.Z")
    p_diff.add_argument("--to", dest="v_to", required=True, metavar="vX.Y.Z")
    p_diff.add_argument("--check", action="store_true", help="쓰지 않고 달라질 파일이 있으면 종료 코드 1")

    p_map = sub.add_parser("map", help="화면 지도 wiki/화면-지도.md를 만든다")
    p_map.add_argument("--root")
    p_map.add_argument("--check", action="store_true", help="쓰지 않고 달라질 내용이 있으면 종료 코드 1")

    p_draft = sub.add_parser("draft", help="승인 전 초안을 검사하고 버전을 계산한다")
    draft_sub = p_draft.add_subparsers(dest="draft_command", required=True)
    p_dcheck = draft_sub.add_parser("check", help="초안 한 쌍을 raw/에 저장했다고 가정하고 lint를 돌린다")
    p_dcheck.add_argument("folder", help="drafts/<앱>/<화면ID>_<화면이름>/")
    p_dcheck.add_argument("--root")
    p_bump = draft_sub.add_parser("bump", help="초안이 올려야 할 새 버전과 바뀐 ID를 계산한다")
    p_bump.add_argument("folder", help="drafts/<앱>/<화면ID>_<화면이름>/")
    p_bump.add_argument("--root")
    p_dprog = draft_sub.add_parser("progress", help="진행 기록 progress.yaml이 YAML로 읽히고 형식에 맞는지 검사한다")
    p_dprog.add_argument("folder", help="drafts/<앱>/<화면ID>_<화면이름>/")
    p_dprog.add_argument("--root")

    p_save = sub.add_parser("save", help="승인된 초안 한 쌍을 raw/에 저장한다")
    p_save.add_argument("folder", help="drafts/<앱>/<화면ID>_<화면이름>/")
    p_save.add_argument("--root")
    p_save.add_argument("--check", action="store_true", help="쓰지 않고 사전 검사만 하고 생성 예정 파일을 보여 준다")

    sub.add_parser("version", help="플러그인, 설정, 화면 모델 형식 버전을 보여 준다")

    args = parser.parse_args(argv)

    if args.command == "version":
        print(f"plugin\t{compat.plugin_version()}")
        print(f"config_version\t{compat.CONFIG_VERSION}")
        print(f"schema_version\t{compat.SCHEMA_VERSION}")
        print(f"readable_schema_versions\t{','.join(compat.READABLE_SCHEMA_VERSIONS)}")
        return 0

    root = find_root(args.root)

    if args.command == "init":
        prefixes = [p.strip() for p in args.prefixes.split(",") if p.strip()]
        try:
            lines = init_cmd.run(root, args.app, prefixes, args.base_ref,
                                 args.commit_build, args.private_pages, args.mask_names,
                                 args.impl_path, args.dry_run)
        except init_cmd.InitError as exc:
            print(f"오류\t{exc}", file=sys.stderr)
            return 1
        print(f"대상\t{root}")
        for line in lines:
            print(line)
        return 0

    if args.command == "sync":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(errors="backslashreplace")
        sys.stderr.reconfigure(errors="backslashreplace")
        out, err = sync_cmd.run(root, args.dry_run, args.force)
        for line in err:
            print(line, file=sys.stderr)
        for line in out:
            print(line)
        return 1 if any(line.startswith(compat.ERROR + "\t") for line in out) else 0

    if args.command == "check":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        issues = compat.check(root)
        for level, rel, msg in issues:
            print(f"{level}\t{rel}\t{msg}")
        if not issues:
            print("통과")
        return 1 if any(level == compat.ERROR for level, _, _ in issues) else 0

    if args.command == "lint":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(errors="backslashreplace")
        issues = lint.run(root, args.base, args.notes)
        for issue in issues:
            print(lint.format_issue(issue))
        return 1 if any(i.level == compat.ERROR for i in issues) else 0

    if args.command == "render":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(errors="backslashreplace")
        lines, code = render_cmd.run(root, args.screen, args.check, args.format)
        for line in lines:
            print(line)
        return code

    if args.command == "diff":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(errors="backslashreplace")
        lines, code = diff_cmd.run(root, args.screen_id, args.v_from, args.v_to, args.check)
        for line in lines:
            print(line)
        return code

    if args.command == "map":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(errors="backslashreplace")
        lines, code = map_cmd.run(root, args.check)
        for line in lines:
            print(line)
        return code

    if args.command == "draft":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(errors="backslashreplace")
        command = {"check": draft_cmd.check, "bump": draft_cmd.bump,
                   "progress": draft_progress.run}[args.draft_command]
        lines, code = command(root, args.folder)
        for line in lines:
            print(line)
        return code

    if args.command == "save":
        if not root.is_dir():
            print(f"오류\t{root}\t대상 폴더가 없거나 폴더가 아니다", file=sys.stderr)
            return 1
        sys.stdout.reconfigure(errors="backslashreplace")
        lines, code = save_cmd.save(root, args.folder, args.check)
        for line in lines:
            print(line)
        return code

    return 2
