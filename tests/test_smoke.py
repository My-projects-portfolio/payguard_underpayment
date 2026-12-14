import pytest

from payguard import main


def test_main_prints_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    assert "Hello from payguard" in capsys.readouterr().out
