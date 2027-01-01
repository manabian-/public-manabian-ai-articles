uv pip install --target /tmp/example-lib humanize==4.12.3
PYTHONPATH=/tmp/example-lib python3 -c 'import humanize; print(humanize.__version__)'
