import pytest

from ops.pipeline import ready_ids
from ops.policy import scan, validate


def test_rejects_extra_iam_action():
    manifest, _ = scan()
    with pytest.raises(ValueError, match="reader permissions"):
        validate(
            manifest,
            {"Statement": [{"Effect": "Allow", "Action": ["ec2:*"], "Resource": "*"}]},
        )


@pytest.mark.parametrize(
    "key,value",
    [
        ("privileged", True),
        ("readOnlyRootFilesystem", False),
        ("capabilities", {"add": ["ALL"]}),
    ],
)
def test_rejects_unsafe_worker(key, value):
    from ops.policy import READS

    manifest, _ = scan()
    manifest["spec"]["template"]["spec"]["containers"][0]["securityContext"][key] = (
        value
    )
    with pytest.raises(ValueError):
        validate(
            manifest,
            {
                "Statement": [
                    {"Effect": "Allow", "Action": list(READS), "Resource": "*"}
                ]
            },
        )


def test_ready_excludes_terminating_and_pending():
    def pod(uid, status, deleted=None):
        return {
            "metadata": {
                "uid": uid,
                "name": "worker-" + uid,
                "deletionTimestamp": deleted,
            },
            "status": {"conditions": [{"type": "Ready", "status": status}]},
        }

    assert ready_ids(
        [pod("a", "True", "now"), pod("b", "False"), pod("c", "True")]
    ) == {"c": "worker-c"}
