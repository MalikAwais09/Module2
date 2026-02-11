import os
import sys
from dotenv import load_dotenv
from github import Github, Auth
from langchain_text_splitters import RecursiveCharacterTextSplitter, Language

# Load environment variables
load_dotenv()

def get_language_from_extension(file_path):
    """
    Map file extension to LangChain Language enum.
    """
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()
    mapping = {
        '.py': Language.PYTHON,
        '.js': Language.JS,
        '.ts': Language.TS,
        '.java': Language.JAVA,
        '.go': Language.GO,
        '.cpp': Language.CPP,
        '.c': Language.CPP,
        '.h': Language.CPP,
        '.cs': Language.CSHARP,
        '.php': Language.PHP,
        '.rb': Language.RUBY,
        '.rs': Language.RUST,
        '.scala': Language.SCALA,
        '.swift': Language.SWIFT,
        '.md': Language.MARKDOWN,
        '.sol': Language.SOL,
        '.html': Language.HTML,
    }
    return mapping.get(ext)

def fetch_repo_content(repo_name):
    """
    Fetches content from a GitHub repository, ignoring binary files and specific directories.
    """
    # Clean the input
    clean_name = repo_name.split('github.com/')[-1].strip().rstrip('/')
    if clean_name.endswith(".git"):
         clean_name = clean_name[:-4]

    print(f"Ingesting new repository: {clean_name}")
         
    token = os.getenv("GITHUB_TOKEN")
    g = None
    
    if token:
        try:
            auth = Auth.Token(token)
            g = Github(auth=auth)
            # Verify the token works by getting user, otherwise fall back
            g.get_user().login
            print(f"Connecting to GitHub as Authenticated User...")
        except Exception as e:
            print(f"Error authenticating with GitHub token: {e}")
            print("Falling back to unauthenticated access (Guest)...")
            g = Github()
    else:
        print("Warning: Using unauthenticated access. You will likely hit a 60-request/hour rate limit. For multi-repo support, please add a GITHUB_TOKEN.")
        g = Github()

    try:
        # Check rate limit
        rate_limit = g.get_rate_limit().rate
        print(f"Remaining GitHub API requests: {rate_limit.remaining}")
    except Exception as e:
        print(f"Error checking rate limit: {e}")

    try:
        repo = g.get_repo(clean_name)
    except Exception as e:
        if "404" in str(e):
            raise ValueError(f"Repository '{clean_name}' not found (404). Please check the name or your permissions.")
        elif "403" in str(e) or "rate limit" in str(e).lower():
            raise ValueError("GitHub Rate Limit exceeded for this IP/Token. Please wait or add a valid GITHUB_TOKEN.")
        else:
            raise RuntimeError(f"Error accessing repository '{clean_name}': {e}")

    contents = []
    queue = []
    
    # Start with root contents
    try:
        queue.extend(repo.get_contents(""))
    except Exception as e:
         raise RuntimeError(f"Error reading root contents of '{clean_name}': {e}")

    ignored_dirs = {'.git', 'node_modules', '__pycache__', 'venv', '.venv', '.idea', '.vscode', 'dist', 'build'}
    ignored_exts = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', '.pdf', '.zip', '.tar', '.gz', '.pyc', '.exe', '.dll', '.so', '.dylib', '.class', '.jar'}

    while queue:
        try:
            file_content = queue.pop(0)
            
            if file_content.type == "dir":
                if file_content.name in ignored_dirs:
                    continue
                queue.extend(repo.get_contents(file_content.path))
            else:
                _, ext = os.path.splitext(file_content.name)
                if ext.lower() in ignored_exts:
                    continue
                
                try:
                    # content is bytes, we need string
                    decoded_content = file_content.decoded_content.decode('utf-8')
                    contents.append({
                        "path": file_content.path,
                        "content": decoded_content,
                        "language": get_language_from_extension(file_content.path)
                    })
                except UnicodeDecodeError:
                    continue
                except Exception as e:
                    print(f"Error reading file '{file_content.path}': {e}")
                    continue
                    
        except Exception as e:
            if "403" in str(e) or "rate limit" in str(e).lower():
                raise ValueError("GitHub Rate Limit exceeded during file traversal.")
            else:
                print(f"Error processing queue item: {e}")
                continue

    if not contents:
        print(f"Warning: No text files found in {clean_name}.")
    else:
        print(f"Successfully found {len(contents)} files in {clean_name}.")
        
    return contents

def get_latest_commit(repo_name):
    """
    Get the SHA of the latest commit on the default branch.
    """
    # Clean the input
    clean_name = repo_name.split('github.com/')[-1].strip().rstrip('/')
    if clean_name.endswith(".git"):
         clean_name = clean_name[:-4]

    token = os.getenv("GITHUB_TOKEN")
    g = None
    
    if token:
        try:
            auth = Auth.Token(token)
            g = Github(auth=auth)
        except:
            g = Github()
    else:
        g = Github()

    try:
        repo = g.get_repo(clean_name)
        branch = repo.get_branch(repo.default_branch)
        return branch.commit.sha
    except Exception as e:
        # Fallback or error
        print(f"Error fetching commit SHA for {clean_name}: {e}")
        return None

def chunk_content(file_data):
    """
    Chunks the content using RecursiveCharacterTextSplitter.
    """
    content = file_data["content"]
    language = file_data["language"]
    
    if language:
        splitter = RecursiveCharacterTextSplitter.from_language(
            language=language,
            chunk_size=1000,
            chunk_overlap=100
        )
    else:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=100
        )
        
    chunks = splitter.create_documents([content], metadatas=[{"path": file_data["path"]}])
    return chunks

if __name__ == "__main__":
    # Test block
    # Check if a repo name is provided as an argument, otherwise prompt or use default
    if len(sys.argv) > 1:
        repo_name = sys.argv[1]
    else:
        repo_name = input("Enter a GitHub repository (e.g., 'owner/repo'): ")
    
    if not repo_name:
        print("No repository provided.")
        sys.exit(1)

    print(f"Fetching content from: {repo_name}...")
    try:
        repo_files = fetch_repo_content(repo_name)
        print(f"Found {len(repo_files)} text files.")
        
        all_chunks = []
        for file_data in repo_files:
            file_chunks = chunk_content(file_data)
            all_chunks.extend(file_chunks)
            
        print(f"Total chunks created: {len(all_chunks)}")
        
        # Print a sample chunk if available
        if all_chunks:
            print("\nSample Chunk:")
            print(f"Source: {all_chunks[0].metadata['path']}")
            print("-" * 20)
            print(all_chunks[0].page_content[:200] + "...")
            
    except Exception as e:
        print(f"An error occurred: {e}")
