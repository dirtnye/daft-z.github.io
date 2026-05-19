import pytest
import pytest_asyncio


@pytest.fixture
def tmp_db(tmp_path):
    return str(tmp_path / "test.db")
