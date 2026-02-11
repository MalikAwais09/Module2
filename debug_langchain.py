import langchain
print(f"LangChain version: {langchain.__version__}")
print(f"LangChain path: {langchain.__path__}")
try:
    import langchain.text_splitter
    print("langchain.text_splitter found")
except ImportError as e:
    print(f"langchain.text_splitter failed: {e}")

try:
    import langchain_text_splitters
    print("langchain_text_splitters found")
except ImportError as e:
    print(f"langchain_text_splitters failed: {e}")
