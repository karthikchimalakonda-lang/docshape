# Releasing (maintainers)

Releases publish to PyPI from GitHub Actions with **Trusted Publishing**. No API token is stored in the repository.

## One-time setup

1. Create an account on [pypi.org](https://pypi.org) and enable 2FA.
2. Go to **PyPI → Your account → Publishing → Add a new pending publisher**:

   | Field | Value |
   |---|---|
   | PyPI project name | `docshape` |
   | Owner | `karthikchimalakonda-lang` |
   | Repository | `docshape` |
   | Workflow name | `release.yml` |
   | Environment | `pypi` |

3. In GitHub: **Settings → Environments → New environment → `pypi`**. Optionally require a reviewer.

## Each release

```bash
# 1. Bump the version
#    src/docshape/_version.py  ->  __version__ = "0.2.0"
# 2. Move "Unreleased" notes under a new heading in CHANGELOG.md
git commit -am "chore(release): v0.2.0"
git tag -a v0.2.0 -m "v0.2.0"
git push origin main --tags
```

The `release` workflow then:

```
tag v* pushed → run tests → build sdist + wheel → check tag == package version → publish to PyPI → GitHub Release
```

## Versioning

[Semantic Versioning](https://semver.org): `MAJOR.MINOR.PATCH`. Before 1.0, a minor bump may contain breaking changes; list them under **Changed** in the changelog.
