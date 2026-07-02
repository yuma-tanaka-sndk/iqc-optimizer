#!/bin/bash
set -e

CODE_SERVER=$(find /vscode/vscode-server/bin -name code-server | head -n 1)

$CODE_SERVER --install-extension .devcontainer/sndk-marketplace-*.vsix