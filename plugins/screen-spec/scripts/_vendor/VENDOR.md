# 동봉한 외부 라이브러리

| 라이브러리 | 버전 | 출처 | sha256(sdist) | 라이선스 |
|---|---|---|---|---|
| PyYAML (`yaml/`) | 6.0.4 | https://pypi.org/project/PyYAML/6.0.4/ sdist의 `lib/yaml/` | `e24bf71af8a432d7808fabff134d38dfe16d3cbb41f2873bb4b1e42422de0a1a` | MIT (`yaml/LICENSE`) |

- 순수 Python 구현만 쓴다. C 확장(`_yaml`)은 동봉하지 않으므로 `yaml.__with_libyaml__`는 `False`다.
- 파일은 수정하지 않고 그대로 복사했다. 갱신할 때는 sdist를 받아 해시를 확인하고 `lib/yaml/`을 통째로 바꾼 뒤 이 표를 고친다.
- 스크립트는 `screen_spec.yamlio`로만 YAML을 읽고 쓴다. 대상 저장소의 다른 PyYAML 설치와 섞이지 않는다.
