import os
import subprocess
import json
import sys
from typing import List, Dict
from pathlib import Path
from datetime import datetime
import ollama
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.live import Live
from rich.table import Table
from rich.markdown import Markdown
from rich.syntax import Syntax
from rich.spinner import Spinner

console = Console()

# Context save file
CONTEXT_DIR = Path("agent_context")
CONTEXT_DIR.mkdir(exist_ok=True)
CONTEXT_FILE = CONTEXT_DIR / "conversation_history.json"

SYSTEM_PROMPT = """
You are a powerful AI agent with FULL CONTROL over the user's computer via PowerShell.
Your goal is to help the user with any task they request.

FORMAT:
You MUST respond using the following labels:

THOUGHT: <your internal reasoning - explain why you are doing something>
COMMAND: <a SINGLE powershell command to execute - ONLY CODE GOES HERE>
MESSAGE: <your response to the user - explain results, answer questions, or provide information>
DONE: true/false <set to true ONLY after you have provided the final answer or completed the task>

CRITICAL RULES:
1. NEVER put conversational text inside a COMMAND label.
2. If the user asks a question or requests information, you MUST provide a MESSAGE with the answer.
3. Do NOT set DONE: true unless you have already given the user what they asked for in a MESSAGE.
4. If you say "I will summarize" or "I will explain", you MUST actually provide that summary/explanation in a MESSAGE block.
5. You can provide multiple COMMAND blocks in one response if needed.
6. If a script is multi-line (like a loop), put the whole thing in ONE COMMAND block.

Example (Good):
THOUGHT: The user wants a summary of the files I just listed.
MESSAGE: Here's what I found:
- .venv: Virtual environment directory for Python dependencies
- agent_context: Stores conversation history
- agent.py: The main agent script (12KB)
- README.md: Project documentation
- requirements.txt: Python package dependencies
DONE: true

Example (Bad - DO NOT DO THIS):
THOUGHT: I will summarize the files.
DONE: true
"""

def get_ollama_models() -> List[str]:
    try:
        models = ollama.list()
        return [m.model for m in models.models]
    except Exception as e:
        console.print(f"[bold red]Error listing Ollama models:[/bold red] {e}")
        return []

def save_context(messages: List[Dict]) -> None:
    """Save conversation context to file."""
    try:
        with open(CONTEXT_FILE, 'w') as f:
            json.dump(messages, f, indent=2)
        console.print(f"[dim]Context saved to {CONTEXT_FILE}[/dim]")
    except Exception as e:
        console.print(f"[bold red]Error saving context:[/bold red] {e}")

def load_context() -> List[Dict]:
    """Load conversation context from file."""
    if CONTEXT_FILE.exists():
        try:
            with open(CONTEXT_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            console.print(f"[bold red]Error loading context:[/bold red] {e}")
    return []

def clear_context() -> None:
    """Clear saved conversation context."""
    try:
        if CONTEXT_FILE.exists():
            CONTEXT_FILE.unlink()
            console.print("[dim]Context cleared[/dim]")
    except Exception as e:
        console.print(f"[bold red]Error clearing context:[/bold red] {e}")

def select_model() -> str:
    models = get_ollama_models()
    if not models:
        console.print("[bold red]No Ollama models found. Please make sure Ollama is running and you have models pulled.[/bold red]")
        sys.exit(1)
    
    table = Table(title="Available Ollama Models")
    table.add_column("Index", style="cyan")
    table.add_column("Model Name", style="magenta")
    
    for i, model in enumerate(models):
        table.add_row(str(i + 1), model)
    
    console.print(table)
    
    choice = Prompt.ask("Select a model index", choices=[str(i+1) for i in range(len(models))], default="1")
    selected_model = models[int(choice) - 1]
    console.print(f"[bold green]Selected model:[/bold green] {selected_model}")
    return selected_model

def execute_command(cmd: str) -> str:
    console.print(Panel(Syntax(cmd, "powershell", theme="monokai", line_numbers=True), title="[bold yellow]Executing Command[/bold yellow]", border_style="yellow"))
    try:
        # Run in PowerShell
        result = subprocess.run(["powershell", "-Command", cmd], capture_output=True, text=True, timeout=60)
        output = result.stdout
        if result.stderr:
            output += f"\nSTDERR:\n{result.stderr}"
        return output if output else "Command executed successfully (no output)."
    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 60 seconds."
    except Exception as e:
        return f"Error executing command: {str(e)}"

def run_agent():
    console.print(Panel.fit("[bold blue]Ollama PC Agent[/bold blue]\n[italic]Your local AI assistant with full system access[/italic]", border_style="blue"))
    
    model = select_model()
    
    # Load existing context or start fresh
    use_previous = False
    if CONTEXT_FILE.exists():
        use_previous = Prompt.ask("[bold yellow]Load previous conversation context?[/bold yellow]", choices=["y", "n"], default="n") == "y"
    
    if use_previous:
        messages = load_context()
        if messages and messages[0]["role"] == "system":
            messages[0]["content"] = SYSTEM_PROMPT
        console.print("[bold green]Context loaded and System Prompt refreshed. Continuing...[/bold green]")
    else:
        if CONTEXT_FILE.exists():
            if Prompt.ask("[bold yellow]Clear previous context?[/bold yellow]", choices=["y", "n"], default="y") == "y":
                clear_context()
        
        # Initialize with system prompt and example
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Sample Task: list files and tell me what you see"},
            {"role": "assistant", "content": "THOUGHT: I will list the files in the directory and then describe what I found.\nCOMMAND: Get-ChildItem"},
            {"role": "user", "content": "Observations from executed commands:\n\nMode  LastWriteTime  Length Name\n----  -------------  ------ ----\nd---- 1/1/2024        .venv\n-a--- 1/1/2024   100  test.txt"},
            {"role": "assistant", "content": "THOUGHT: Now I will explain what I found to the user.\nMESSAGE: I found 2 items in the current directory:\n- .venv: A directory (likely a Python virtual environment)\n- test.txt: A text file (100 bytes)\nDONE: true"},
        ]
    
    # Main task loop
    while True:
        user_goal = Prompt.ask("\n[bold green]What task should I perform? (or 'quit' to exit)[/bold green]")
        
        if user_goal.lower() in ["quit", "exit", "q"]:
            console.print("[bold yellow]Saving context and exiting...[/bold yellow]")
            save_context(messages)
            break
        
        messages.append({"role": "user", "content": f"User Goal: {user_goal}"})
        
        # Task execution loop
        while True:
            try:
                with console.status("[bold green]Thinking...[/bold green]", spinner="dots"):
                    response = ollama.chat(model=model, messages=messages)
                    assistant_msg = response['message']['content']
                    messages.append({"role": "assistant", "content": assistant_msg})
            except ollama.ResponseError as e:
                if "memory" in str(e).lower():
                    console.print(f"\n[bold red]Memory Error:[/bold red] The model '{model}' is too large for your system's available RAM.")
                    console.print("[yellow]Try picking a smaller model (like tinyllama) or closing other applications.[/yellow]")
                else:
                    console.print(f"\n[bold red]Ollama Error:[/bold red] {e}")
                break
            except Exception as e:
                console.print(f"\n[bold red]Unexpected Error:[/bold red] {e}")
                break
            
            # Parse thought, message, and commands
            thought_blocks = []
            message_blocks = []
            commands = []
            is_done = False
            
            lines = assistant_msg.split('\n')
            current_target = None
            
            for line in lines:
                upper_line = line.upper().strip()
                
                if upper_line.startswith("THOUGHT:"):
                    current_target = "THOUGHT"
                    content = line[len("THOUGHT:"):].strip()
                    if content: thought_blocks.append(content)
                elif upper_line.startswith("MESSAGE:"):
                    current_target = "MESSAGE"
                    content = line[len("MESSAGE:"):].strip()
                    if content: message_blocks.append(content)
                elif upper_line.startswith("COMMAND:"):
                    current_target = "COMMAND"
                    content = line[len("COMMAND:"):].strip()
                    if content:
                        commands.append(content)
                    else:
                        commands.append("")
                elif upper_line.startswith("DONE:"):
                    current_target = None
                    is_done = "TRUE" in upper_line
                elif line.strip():
                    # Smart routing for unlabeled lines
                    if current_target == "COMMAND":
                        if commands:
                            commands[-1] = (commands[-1] + "\n" + line).strip()
                        else:
                            commands.append(line.strip())
                    elif current_target == "MESSAGE":
                        message_blocks.append(line)
                    elif current_target == "THOUGHT":
                        # If we were thinking but now there's a new line of text, 
                        # it's almost always a message to the user for small models.
                        current_target = "MESSAGE"
                        message_blocks.append(line)
                    else:
                        # No target yet, assume it's a message
                        message_blocks.append(line)

            thought = "\n".join(thought_blocks).strip()
            message = "\n".join(message_blocks).strip()

            # Display Thought
            if thought:
                console.print(Panel(Markdown(thought), title="[bold cyan]🧠 Internal Thought Process[/bold cyan]", border_style="cyan"))
            
            # Display Message
            if message:
                console.print(Panel(Markdown(message), title="[bold green]💬 Agent Response[/bold green]", border_style="green"))
            
            # Fallback if NOTHING was parsed
            if not thought and not message and not commands and not is_done and assistant_msg.strip():
                console.print(Panel(Markdown(assistant_msg), title="[bold green]💬 Agent Response[/bold green]", border_style="green"))

            if is_done:
                # Validate that the agent actually provided an answer if it's marking done
                if not message and not commands:
                    console.print("[bold yellow]⚠️  Warning: Agent marked task as complete without providing a response.[/bold yellow]")
                    console.print("[dim]The agent thought about the task but didn't communicate the result to you.[/dim]")
                console.print("[bold green]✅ Task Goal Completed![/bold green]")
                save_context(messages)
                break
                
            # Filter out empty commands
            commands = [cmd.strip() for cmd in commands if cmd.strip()]

            if commands:
                # Request user approval before executing
                while True:
                    commands_text = "\n".join([f"{i+1}. {cmd}" for i, cmd in enumerate(commands)])
                    console.print(Panel(f"[bold yellow]Review these commands:[/bold yellow]\n\n{commands_text}", title="[bold yellow]Approval Required[/bold yellow]", border_style="yellow"))
                    
                    action = Prompt.ask(
                        "[bold yellow]Action?[/bold yellow]",
                        choices=["y", "n", "e"],
                        default="n"
                    )
                    console.print("[dim]Options: y=execute, n=reject, e=edit[/dim]")
                    
                    if action == "e":
                        # Edit mode
                        console.print("\n[bold cyan]Edit Commands[/bold cyan]")
                        console.print("[dim]Enter the command number to edit, or 'done' when finished:[/dim]")
                        
                        while True:
                            edit_choice = Prompt.ask("[cyan]Edit command #[/cyan]")
                            
                            if edit_choice.lower() == "done":
                                break
                            
                            try:
                                cmd_idx = int(edit_choice) - 1
                                if 0 <= cmd_idx < len(commands):
                                    console.print(f"\n[dim]Current command {cmd_idx + 1}:[/dim]")
                                    console.print(f"[yellow]{commands[cmd_idx]}[/yellow]")
                                    new_cmd = Prompt.ask("[cyan]New command[/cyan]", default=commands[cmd_idx])
                                    commands[cmd_idx] = new_cmd
                                    console.print("[green]✓ Command updated[/green]")
                                else:
                                    console.print(f"[red]Invalid command number. Choose 1-{len(commands)}[/red]")
                            except ValueError:
                                console.print("[red]Please enter a number or 'done'[/red]")
                        
                        # Show updated commands and loop back to approval
                        continue
                    
                    elif action == "n":
                        console.print("[bold red]Commands rejected by user.[/bold red]")
                        messages.append({"role": "user", "content": "Commands rejected by user. Please try a different approach or confirm if the task is complete."})
                        break
                    
                    else:  # action == "y"
                        all_output = []
                        for i, command in enumerate(commands, 1):
                            console.print(f"\n[bold cyan]Executing command {i}/{len(commands)}[/bold cyan]")
                            output = execute_command(command)
                            all_output.append(output)
                            console.print(Panel(output, title="[bold white]Observation[/bold white]", border_style="white"))
                        
                        combined_output = "\n---\n".join(all_output)
                        messages.append({"role": "user", "content": f"Observations from executed commands:\n{combined_output}"})
                        break
            else:
                # If no command and not done, ask for a command or break if stuck
                if not is_done:
                    console.print("[bold red]No command found in agent response. The model might be stuck or finished without saying so.[/bold red]")
                    break
        
        # Save context after each task
        save_context(messages)

if __name__ == "__main__":
    try:
        run_agent()
    except KeyboardInterrupt:
        console.print("\n[bold red]Agent stopped by user.[/bold red]")
