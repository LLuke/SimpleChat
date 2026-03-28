# SimpleChat Integration Tests

## Overview

Integration tests verify the full application stack by testing the Flask web interface against the existing API server.

## Test Structure

```
integration_tests/
├── __init__.py           # Package marker
├── mock_server.py        # Mock API server (for offline testing)
├── test_integration.py   # Integration test cases (uses real API)
├── test_config.toml      # Test configuration
├── run_integration_tests.sh  # Convenience script (needs mock server fix)
└── README.md             # This file
```

## Running Tests

### Integration Tests (using existing API server)

```bash
python -m integration_tests.test_integration
```

This uses the API server configured via environment variables or config.toml.

### Unit Tests

```bash
python -m unittest discover tests/
```

## Test Results

- **Unit Tests**: 34 tests ✅
- **Integration Tests**: 9 tests ✅

## Integration Test Cases

1. **Index Route**: Verifies HTML is returned, contains "SimpleChat", and shows correct API URL
2. **Chat Endpoint**: Tests streaming chat responses (200 status, streaming data, content)
3. **Reasoning Content**: Verifies reasoning_content is properly streamed
4. **Error Handling**: Tests error message for missing messages
5. **API Server**: Verifies /v1/models endpoint works

## Configuration

Set environment variables to override defaults:
```bash
export SIMPLECHAT_API_BASE_URL=http://your-server:8000/v1
export SIMPLECHAT_API_MODEL=your-model-name
python -m integration_tests.test_integration
```

## Notes

- The mock_server.py exists for offline testing but has a streaming response issue
- Tests include various scenarios: streaming, reasoning content, error handling
