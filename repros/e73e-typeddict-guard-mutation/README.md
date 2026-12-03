# e73e-typeddict-guard-mutation: TypedDict not-required key guard survives intervening mutation, losing reportTypedDictNotRequiredAccess (Open Library)

- Records: P1256, P1257
- Responsible commit: e73e6c209
- Rule(s): 
- Status: verified

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:32:16 - error: Could not access item in TypedDict
  "birth" is not a required key in "Author", so access may result in runtime exception
  "death" is not a required key in "Author", so access may result in runtime exception (reportTypedDictNotRequiredAccess)
main.py:38:16 - error: Could not access item in TypedDict
  "birth" is not a required key in "Author", so access may result in runtime exception
  "death" is not a required key in "Author", so access may result in runtime exception (reportTypedDictNotRequiredAccess)
main.py:45:16 - error: Could not access item in TypedDict
  "birth" is not a required key in "Author", so access may result in runtime exception
  "death" is not a required key in "Author", so access may result in runtime exception (reportTypedDictNotRequiredAccess)
main.py:52:16 - error: Could not access item in TypedDict
  "birth" is not a required key in "Author", so access may result in runtime exception
  "death" is not a required key in "Author", so access may result in runtime exception (reportTypedDictNotRequiredAccess)
main.py:59:16 - error: Could not access item in TypedDict
  "birth" is not a required key in "Author", so access may result in runtime exception
  "death" is not a required key in "Author", so access may result in runtime exception (reportTypedDictNotRequiredAccess)
```

## Output on main 2981f9f1ce

```
main.py:45:16 - error: Could not access item in TypedDict
  "birth" is not a required key in "Author", so access may result in runtime exception
  "death" is not a required key in "Author", so access may result in runtime exception (reportTypedDictNotRequiredAccess)
main.py:59:16 - error: Could not access item in TypedDict
  "birth" is not a required key in "Author", so access may result in runtime exception
  "death" is not a required key in "Author", so access may result in runtime exception (reportTypedDictNotRequiredAccess)
```
