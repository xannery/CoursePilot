import pytest
from sandbox_check import validate

def test_loopback_and_inactive_tunnels():
    validate(10001, {'lo': 0x49, 'tunl0': 0x80, 'sit0': 0x80})

@pytest.mark.parametrize('uid,flags', [
    (0, {'lo': 0x49}),
    (10001, {'lo': 0x49, 'eth0': 0x1}),
    (10001, {}),
])
def test_reject_unsafe_environment(uid, flags):
    with pytest.raises(RuntimeError):
        validate(uid, flags)
