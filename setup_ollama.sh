#!/bin/bash
# Setup Ollama models for ESAVE
# This script pulls the required Ollama models for the EMV validator

echo "===================================================="
echo "ESAVE Ollama Model Setup"
echo "===================================================="

# Check if Ollama is running
echo ""
echo "1. Checking if Ollama is running..."
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "❌ Ollama is not running!"
    echo ""
    echo "Please start Ollama in another terminal:"
    echo "  - macOS: brew services start ollama"
    echo "  - Or just run: ollama serve"
    echo ""
    exit 1
fi

echo "✓ Ollama is running"

# Pull the main LLM model
echo ""
echo "2. Pulling Mistral 7B model (this may take 5-10 minutes)..."
ollama pull mistral:7b-instruct-v0.3-q4_K_M

if [ $? -ne 0 ]; then
    echo "⚠ Failed to pull Mistral model. Trying alternative..."
    ollama pull mistral:latest
fi

# Pull the embedding model
echo ""
echo "3. Pulling embedding model (nomic-embed-text)..."
ollama pull nomic-embed-text

if [ $? -ne 0 ]; then
    echo "⚠ Failed to pull nomic-embed-text. Trying alternative..."
    ollama pull mxbai-embed-large
fi

# Optional: Pull fallback model
echo ""
echo "4. (Optional) Pulling fallback model (phi3:mini)..."
ollama pull phi3:mini

# Verify models are installed
echo ""
echo "5. Verifying installed models..."
ollama list

echo ""
echo "===================================================="
echo "✓ Setup Complete!"
echo "===================================================="
echo ""
echo "You can now:"
echo "  - Run test: python test_upload.py"
echo "  - Start app: source venv/bin/activate && python -m esave.ui.app"
echo ""
