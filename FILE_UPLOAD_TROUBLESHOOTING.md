# File Upload Troubleshooting Guide

## Investigation Results

✅ **Good News:** The file upload functionality works correctly for both `.md` and `.pdf` files.

The issue you were experiencing is **not a file upload problem**, but rather **missing Ollama models** that the system tries to use for enhanced analysis.

## The Real Issue: Ollama Models Not Loaded

When you upload files, ESAVE tries to:
1. **Extract text** from your file ✅ (Works fine)
2. **Generate embeddings** for semantic search ❌ (Needs `nomic-embed-text` model)
3. **Analyze content** with LLM ❌ (Needs `mistral:7b` model)

The upload appears to fail because these models aren't available, even though the core processing works.

## Solution: Load the Ollama Models

### Option 1: Quick Setup (Recommended)

Run the automated setup script:

```bash
cd /Users/srinivasvaradan/ESAVE/emv-spec-validator
./setup_ollama.sh
```

This will:
- Verify Ollama is running
- Download and install Mistral 7B (main LLM) - ~5-10 minutes
- Download and install nomic-embed-text (embeddings) - ~2 minutes
- Download and install phi3:mini (fallback model) - ~1 minute

### Option 2: Manual Setup

If the script doesn't work, run these commands in your terminal:

```bash
# 1. Verify Ollama is running
curl http://localhost:11434/api/tags

# 2. Pull the main LLM model
ollama pull mistral:7b-instruct-v0.3-q4_K_M

# 3. Pull the embedding model  
ollama pull nomic-embed-text

# 4. (Optional) Pull fallback model
ollama pull phi3:mini

# 5. Verify installation
ollama list
```

### Checking Ollama Status

If Ollama is not running, start it:

```bash
# macOS with Homebrew
brew services start ollama

# Or just run it directly
ollama serve
```

Then check it's working:

```bash
curl http://localhost:11434/api/tags
```

You should see output like:
```json
{
  "models": [
    {
      "name": "mistral:7b-instruct-v0.3-q4_K_M:latest",
      "modified_at": "2026-01-26T14:00:00.000Z",
      "size": 4000000000,
      "digest": "..."
    }
  ]
}
```

## Testing File Upload After Setup

Once models are loaded, test the upload:

```bash
cd /Users/srinivasvaradan/ESAVE/emv-spec-validator
source venv/bin/activate
python test_upload.py
```

## What Each Model Does

| Model | Purpose | Size | Time to Download |
|-------|---------|------|------------------|
| `mistral:7b-instruct-v0.3-q4_K_M` | Main LLM for analysis | ~4GB | 5-10 min |
| `nomic-embed-text` | Generate text embeddings | ~300MB | 1-2 min |
| `phi3:mini` | Fallback LLM (lightweight) | ~2GB | 3-5 min |

## Supported File Types

The system accepts:
- ✅ `.md` (Markdown) 
- ✅ `.pdf` (PDF documents)
- ✅ `.docx` (Word documents)
- ✅ `.txt` (Plain text)
- ✅ `.xml` (XML files)

## FAQ

**Q: Why does the upload seem to hang?**
A: If Ollama models aren't loaded, the app tries to load them on first use, which can take time. This is not a hang - it's working in the background. Check the terminal for progress.

**Q: Can I use it without Ollama models?**
A: Yes! The file upload and basic processing work without models. However, advanced features like semantic search and LLM analysis won't be available.

**Q: How much disk space do I need?**
A: ~7-8GB total for all models (can be less if you skip fallback model)

**Q: Can I use different models?**
A: Yes! Edit `config/settings.yaml` and change the `llm.model` and `embedding.model` settings to use different Ollama models.

## Next Steps

1. **Setup Ollama models:**
   ```bash
   ./setup_ollama.sh
   ```

2. **Test file upload:**
   ```bash
   python test_upload.py
   ```

3. **Start the application:**
   ```bash
   source venv/bin/activate
   python -m esave.ui.app
   ```

4. **Open browser:**
   Navigate to http://127.0.0.1:7860 and upload your EMV specification!

## Still Having Issues?

Check the logs in the terminal where ESAVE is running. Look for error messages containing:
- "404 Not Found" → Model not loaded
- "Connection refused" → Ollama not running
- "Out of memory" → System needs more RAM

Feel free to reach out if you need more help!
