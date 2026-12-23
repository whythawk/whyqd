# SPDX-License-Identifier: BSD-3-Clause
import pytest
from pydantic import ValidationError

from whyqd.config.settings import Settings


@pytest.fixture
def env(tmp_path):
    def written(*lines):
        path = tmp_path / ".env"
        path.write_text("\n".join(lines), encoding="utf-8")
        return Settings(_env_file=path)

    return written


class TestEnvFile:
    def test_another_application_s_settings_ignored(self, env):
        settings = env("DATABASE_URL=postgres://localhost", "whyqd_store=other", "WHYQD_STORE=lists")
        assert settings.WHYQD_STORE == "lists"
        assert not hasattr(settings, "DATABASE_URL")

    @pytest.mark.parametrize("name", ["WHYQD_STOER", "WHYQD_CPUS"], ids=["misspelt", "removed since 1.x"])
    def test_an_unknown_setting_of_whyqd_s_an_error(self, env, name):
        with pytest.raises(ValidationError, match=name):
            env(f"{name}=4")

    def test_every_setting_has_the_prefix(self):
        assert [name for name in Settings.model_fields if not name.startswith(Settings.PREFIX)] == []
