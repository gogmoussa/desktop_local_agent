# Desktop Local Agent

A PowerShell assistant powered by Ollama that executes system commands on your local machine through an AI interface.

## Overview

Desktop Local Agent is a Python-based tool that uses Ollama (a local LLM) to understand natural language tasks and execute them as PowerShell commands. It provides an interactive interface to delegate system administration and file management tasks to an AI assistant.

## Features

- 🤖 **Local AI Processing** - Uses Ollama for completely local, private command generation
- 🎯 **Multi-Model Support** - Select from any Ollama model you have installed
- 💻 **PowerShell Integration** - Executes commands directly on your system
- 🎨 **Rich Terminal UI** - Beautiful, interactive command-line interface
- 🔄 **Iterative Task Execution** - Agent can execute multiple commands to complete complex tasks

## Requirements

- Python 3.7+
- Ollama installed and running locally
- PowerShell 5.1+ (Windows)

## Installation

1. Clone or download this project
2. Install required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Dependencies

- **ollama** - Python client for Ollama API
- **rich** - Terminal formatting and interactive UI components
- **python-dotenv** - Environment variable management

## Usage

Run the agent:
```bash
python agent.py
```

### Workflow

1. The agent will display available Ollama models
2. Select a model by entering the corresponding index number
3. **Optionally load previous conversation context** (if available)
4. Enter tasks one at a time:
   - The agent analyzes your request
   - Generates appropriate PowerShell commands
   - **Asks for your approval** before executing each command
   - Executes approved commands on your system
   - Reports results and continues until the task is complete
5. After each task completes, enter another task or type 'quit' to exit
6. **Context is automatically saved** for future sessions

### Context Management

The agent automatically saves your conversation history to `agent_context/conversation_history.json`. This allows you to:

- **Resume conversations** - The next time you run the agent, you can choose to load the previous context
- **Maintain state** - The agent remembers previous commands and results from earlier tasks
- **Clear history** - You can delete the context file to start fresh, or the agent will ask permission to do so

The agent saves context:
- After each task completes
- When you exit (using 'quit' or Ctrl+C)
- Automatically between tasks

### Example Tasks

- "List all files in the current directory"
- "Create a backup of the Documents folder"
- "Find all text files modified in the last 24 hours"
- "Get system information"

## How It Works

The agent uses a structured prompt format that constrains Ollama to output in a predictable format:

```
THOUGHT: <explanation of what will be done>
COMMAND: <PowerShell command to execute>
COMMAND: <another PowerShell command>
COMMAND: <yet another PowerShell command>
```

You can execute multiple commands in a single response. Commands are executed sequentially in order, and the output from all commands is collected and sent back to the agent for analysis.

Once a task is complete, the agent outputs:
```
DONE: true
```

Each response from Ollama is parsed to extract all commands, which are then executed in PowerShell with output captured for display.

## Security Considerations

⚠️ **Important**: This tool grants an AI system direct execution access to your computer. Use with caution:

- Only run this on trusted systems
- Review generated commands before execution if possible
- Keep Ollama models up to date
- Consider restricting what the agent can do (e.g., read-only operations)

## Configuration

### System Prompt

The system prompt is defined in `agent.py` and controls how the AI generates responses. Modify the `SYSTEM_PROMPT` variable to change the agent's behavior or safety constraints.

### Command Timeout

Commands default to a 60-second timeout. Modify the `timeout` parameter in the `execute_command()` function to adjust.

## Troubleshooting

**No models found**: Ensure Ollama is running and you have pulled at least one model using `ollama pull <model-name>`

**Command timeouts**: Long-running operations may exceed the 60-second limit. Consider breaking them into smaller tasks.

**PowerShell errors**: Some commands may not work as expected. Try using PowerShell-specific syntax (e.g., `Get-ChildItem` instead of `ls`).

## License

No license specified

## Author

Created as a desktop automation tool
