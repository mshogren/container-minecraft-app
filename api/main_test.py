from pathlib import Path

import pytest
from fastapi import HTTPException

import main


class TestStatic:
    @staticmethod
    def test_serves_index_html_for_spa_routes():
        response = main.static("servers")
        assert Path(response.path).name == "index.html"

    @staticmethod
    def test_serves_index_html_for_a_resource_without_a_dot():
        # a path whose last segment has no extension is an SPA route, so this
        # never reaches the filesystem at all
        response = main.static("/etc/passwd")
        assert Path(response.path).name == "index.html"

    @staticmethod
    def test_serves_a_file_inside_the_app():
        response = main.static("package.json")
        assert Path(response.path).name == "package.json"
        assert Path(response.path).parent == main.APP_PATH

    @staticmethod
    @pytest.mark.parametrize("resource", [
        "../api/pyproject.toml",
        "../../api/pyproject.toml",
        "../../../etc/passwd",
        "assets/../../api/pyproject.toml",
        "/etc/passwd.json",
        "..",
        ".",
    ])
    def test_rejects_paths_outside_the_app(resource):
        with pytest.raises(HTTPException) as exception:
            main.static(resource)
        assert exception.value.status_code == 404
