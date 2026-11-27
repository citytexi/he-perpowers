"""YAML 값 두 개가 같은지 본다. 결과는 `a == b`와 같고, 걸리는 시간은 노드 수에 비례한다.

YAML 앵커·별칭은 같은 매핑·목록을 여러 자리에 둔다. 따로 읽은 두 파일이 모두 그렇게 겹쳐 있으면 `==`는
겹친 트리를 펼쳐 비교하므로 겹친 단계마다 시간이 두 배로 는다. same은 이미 비교한 (a 노드, b 노드) 쌍을
기억해 다시 비교하지 않는다. 자기 자신을 품은 값도 끝난다(`==`는 RecursionError).
"""


def same(a, b):
    """a == b. 매핑·목록은 노드 쌍마다 한 번만 비교한다."""
    return _same(a, b, {})


def _same(a, b, memo):
    if not (isinstance(a, (dict, list)) and isinstance(b, (dict, list))):
        return a == b   # 스칼라는 `==` 그대로다(같은 객체의 NaN도 다르다)
    if a is b:
        return True
    if isinstance(a, dict) != isinstance(b, dict) or len(a) != len(b):
        return False
    key = (id(a), id(b))
    if key in memo:
        return memo[key]
    # 비교 중인 쌍을 다시 만나면 같다고 둔다. 그 쌍이 다르면 거짓이 스택을 거슬러 루트까지 올라가므로, 루트가 참이면
    # 그 가정도 모두 맞았다. 그 가정 아래 캐시한 값은 이 호출 안에서만 쓴다(memo는 same 호출마다 새로 만든다)
    memo[key] = True
    if isinstance(a, dict):
        result = all(k in b and _item(v, b[k], memo) for k, v in a.items())
    else:
        result = all(_item(x, y, memo) for x, y in zip(a, b))
    memo[key] = result
    return result


def _item(x, y, memo):
    """컨테이너 안의 값 비교. `==`처럼 같은 객체는 먼저 같다고 본다(같은 NaN 객체를 담은 [nan] == [nan])."""
    return x is y or _same(x, y, memo)
