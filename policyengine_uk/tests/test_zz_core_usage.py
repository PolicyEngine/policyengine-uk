import subprocess, tempfile, time
import pytest
V = "2c155bc7cd5d0719c2e84d206fb12b4ba633bc83"
P = {'3926': '66d99dd1f4c64447eec0ef08e949c0b6481a91a5', '3912': '164b91fec6a13a314c9f2e13e01b9d85b9c723db', '3935': '83efd005808c942a11faac96d3a22ea823b20c29', '3927': 'd15e0bec0a5f2cf0bebbf38eb9afe8499b2dab1c', '2963': 'f8eb7954517afbe7e086d0fbc1d5455b4a2f5dba', '3928': '9a67fefdc4fa972e0126f30dfa7f2eae7ee38ae7', '3930': '53cd90573637d02ac172b0b8f8f76086d96e959b', '3936': 'e13c1578edddae784f2bc8eb94310d046b5e7566', '3598': '22b70b351cc75283c861d734d2a0793f64c374be', '3924': '6625ccac6ccd5212a21ef4c3937eefdecf596fe1', '3913': '3d4de3e1633ef1ffcd96b2802db9eda1faeddc26', '3961': '32a544e950372ec5ce6fac1fe7861e0a5a615737', '3976': '12464cf9b9815735540f80f410aa2271309a097c', '3973': '8bd8c6d961621bdaa6a8b991d4e245a906deb81d', '3991': 'a5796d4b1a73e319ac677f9472b817453e6be0c9', '3990': '880527e5ce8046f9670dceceb5f1a81adb1b467e', '3382': '5b08ce6b82a50931c3207c8d17ddaffacce4c731', '3988': 'cb94be7d0625c49308e5f7da3640057b2caba1bb', '3989': '5b5ddf81b9a7820139eb1b6e97b601c4ca90edb1', '3966': '670844e565b4ebb27419bb22ff43eba3e8333a40', '3968': 'd69c26ba38097b7f28f0b64b92f31dc716856867', '3981': 'c4059a6afa40c9600b7531f4a0e57ce5c612c57b', '3908': '33b5e43d699cb555470328b10ac1a28c2acc1dd0', '3965': 'd60b5aca71f8e4841c3e3465454935f5fd8702b6', '3964': 'ae74174f327cac93a41c768e5e9164ba51091d07', '3967': '7707a53f6a1b78187d3522e30dd40ded1d725aab', '3993': '86bd6e6ff87377cf00a913065aefa8948bdcbef8', '3975': 'a2ec241bd29d98fcd3216211c6c7972548360ba0', '3963': '91f70dabfb03b38e4d330442f0897446a96cd55c', '3972': '4e8d37952ada0d32691f4cfca1895e7af640bb0b', '3974': '6ed4fa487f711dde1fd27ca8797f8e413a15d1c5', '3979': '206f3fba0189e17ae3dc2ec9c85e407c389bb75d', '3978': '5dcdc42dd78c1faf5b80079d4289bb5266da7fb7', '3995': 'b67e26dafd2e243643176d90198e5f611d5d14f8', '3987': '78cd08355eb646b7fdfb23f42d880768d98f8726', '3992': '86d0ea508425e6e927a0592fcccbd94254878316', '3985': 'd4b72a9800f5ecf2bb8000113b956211df50b55b', '3387': 'f59f46041765be10af9328147a5aa8d994fa3b38', '3429': '042d6247a4b5eab5ec7b3481a5dd266145138ceb', '3332': 'daa3ea2c4eb7fc5d5785dac29ae0af28fbfc4304', '3932': '7971c6d2e040a05c89568e6b42c54a4ca5c0772d', '3962': 'a31902199d952a9fc87013bd2db4308e33a48098', '3980': '13189ef055c77a9b4c00e0faef8f377cb0e21fb5', '3986': '5162b582d2a1c229cc0b36ff18eec3d9e2ef492c', '3923': 'b621b99da1c3e31601843b01d6bfb3d1fcaa818a', '3984': 'e92945ea530caa14f67a707757bd4a446a868f9a', '3970': '835200a0714df0f1292b079f5dae6940b46ee80c', '3969': '4fe1c98d3e8a59aa3e24051abf14d6ec6b44c09e', '3977': '0c438649da8822194a5360e16d36daa2131fca31', '3996': 'fa83800858d3c6b6ddcac737d189901e039fdacd', '3971': '41ec7fbde4a94f44ad333bd08a63278f09aa152c', '3013': '5ca23c71298b53be75097b072cbf7afe50c6821f', '4003': '7984da90d134953f4378c854c6728b89a9960b57', '4010': '174dcba1098ec5bc9805012f3b83262a8e2e9f50'}


def run(*a, cwd=None, check=True):
    return subprocess.run(a, cwd=cwd, check=check, capture_output=True, text=True)


def retry(*a):
    for i in range(12):
        r = run(*a, check=False)
        if r.returncode == 0:
            return r
        time.sleep(5 + i)
    raise AssertionError(r.stderr[-400:])


@pytest.mark.parametrize("n", sorted(P))
def test_usage(n):
    retry("git", "fetch", "-q", "origin", V, P[n])
    if run("git", "rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        retry("git", "fetch", "-q", "--unshallow", "--filter=blob:none", "origin", V, P[n])
    r = run("git", "merge-tree", "--write-tree", V, P[n], check=False)
    if r.returncode:
        pytest.fail(f"USAGE {n} CONFLICT", pytrace=False)
    who = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    c = run("git", *who, "commit-tree", r.stdout.split()[0], "-p", V, "-m", "x").stdout.strip()
    d = tempfile.mkdtemp() + "/w"
    retry("git", "worktree", "add", "-q", "--detach", d, c)
    bad = []
    for cmd in (["check-usage"], ["rules", "guard"], ["check-formulas"]):
        q = run("policyengine-core", *cmd, "--base-ref", V, cwd=d, check=False)
        if q.returncode:
            out = [x[:300] for x in (q.stdout + q.stderr).split("\n") if x.strip()]
            bad += [f"USAGE {n} {' '.join(cmd)} EXIT {q.returncode}"] + [f"USAGE {n} | {x}" for x in out[-14:]]
    if bad:
        pytest.fail("\n".join(bad), pytrace=False)
