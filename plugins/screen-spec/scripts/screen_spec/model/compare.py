"""YAML 값 두 개가 같은지 본다. 결과는 `a == b`와 같고, 걸리는 시간은 노드 수에 비례한다.

YAML 앵커·별칭은 같은 매핑·목록을 여러 자리에 둔다. 따로 읽은 두 파일이 모두 그렇게 겹쳐 있으면 `==`는
겹친 트리를 펼쳐 비교하므로 겹친 단계마다 시간이 두 배로 는다. same은 이미 비교한 (a 노드, b 노드) 쌍을
기억해 다시 비교하지 않는다. 자기 자신을 품은 값도 끝난다(`==`는 RecursionError).
"""


def same(a, b):
    """a == b. 매핑·목록은 노드 쌍마다 한 번만 비교한다."""
    return _same(a, b, {})


def _same(a, b, memo):
    if a is b:
        return True   # `==`도 컨테이너 안에서는 같은 객체를 같다고 본다
    if not (isinstance(a, (dict, list)) and isinstance(b, (dict, list))):
        return a == b
    if isinstance(a, dict) != isinstance(b, dict) or len(a) != len(b):
        return False
    key = (id(a), id(b))
    if key in memo:
        return memo[key]
    # 비교 중인 쌍을 다시 만나면 같다고 둔다. 다르면 그 차이가 스택을 거슬러 바깥 결과까지 거짓으로 만든다
    memo[key] = True
    if isinstance(a, dict):
        result = all(k in b and _same(v, b[k], memo) for k, v in a.items())
    else:
        result = all(_same(x, y, memo) for x, y in zip(a, b))
    memo[key] = result
    return result
