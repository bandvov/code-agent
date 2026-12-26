from code_agent import safety, tools


def test_detect_django_tests(workspace):
    safety.set_workspace(workspace)
    (workspace / "manage.py").write_text("# django\n", encoding="utf-8")

    assert tools.detect_test_command() == "python manage.py test"


def test_detect_pytest_from_pyproject(workspace):
    safety.set_workspace(workspace)
    (workspace / "pyproject.toml").write_text(
        "[project]\ndependencies = [\"pytest>=8\"]\n",
        encoding="utf-8",
    )

    assert tools.detect_test_command() == "python -m pytest -q"


def test_detect_pytest_from_ini(workspace):
    safety.set_workspace(workspace)
    (workspace / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")

    assert tools.detect_test_command() == "python -m pytest -q"


def test_detect_node_test_script(workspace):
    safety.set_workspace(workspace)
    (workspace / "package.json").write_text(
        '{"scripts":{"test":"jest"}}',
        encoding="utf-8",
    )

    assert tools.detect_test_command() == "npm test -- --watchAll=false"


def test_detect_rust_and_go_tests(workspace):
    safety.set_workspace(workspace)
    (workspace / "Cargo.toml").write_text("[package]\nname='demo'\n", encoding="utf-8")
    assert tools.detect_test_command() == "cargo test"

    (workspace / "Cargo.toml").unlink()
    (workspace / "go.mod").write_text("module example.com/demo\n", encoding="utf-8")
    assert tools.detect_test_command() == "go test ./..."


def test_detect_unittest_directory(workspace):
    safety.set_workspace(workspace)
    tests_dir = workspace / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_example.py").write_text(
        "import unittest\n",
        encoding="utf-8",
    )

    assert tools.detect_test_command() == "python -m unittest discover -q"


def test_detect_make_test(workspace):
    safety.set_workspace(workspace)
    (workspace / "Makefile").write_text("test:\n\tpytest -q\n", encoding="utf-8")

    assert tools.detect_test_command() == "make test"


def test_no_test_suite_detected(workspace):
    safety.set_workspace(workspace)

    assert tools.detect_test_command() is None
    assert tools.detect_and_run_tests() == "No test suite detected."
