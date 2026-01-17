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
You are a PowerShell assistant. You MUST respond in this format:

THOUGHT: <explain what you will do>
COMMAND: <powershell command>
COMMAND: <another powershell command>
COMMAND: <another powershell command>

When the task is done, use:
THOUGHT: <summarize results>
DONE: true

Example:
THOUGHT: I will create a folder and list its contents.
COMMAND: New-Item -ItemType Directory -Path C:\\test -Force
COMMAND: Get-ChildItem C:\\test

Rules:
1. ONLY use THOUGHT, COMMAND, or DONE.
2. No conversational text.
3. You can execute MULTIPLE commands in one response - just use multiple COMMAND: lines.
4. Commands will be executed in order.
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
        console.print("[bold green]Context loaded. Continuing previous conversation...[/bold green]")
    else:
        if CONTEXT_FILE.exists():
            if Prompt.ask("[bold yellow]Clear previous context?[/bold yellow]", choices=["y", "n"], default="y") == "y":
                clear_context()
        
        # Initialize with system prompt and example
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "Sample Task: list files"},
            {"role": "assistant", "content": "THOUGHT: I will list the files in the directory.\nCOMMAND: Get-ChildItem"},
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
            
            # Parse thought and commands
            thought = ""
            commands = []
            is_done = False
            
            lines = assistant_msg.split('\n')
            for line in lines:
                upper_line = line.upper().strip()
                if upper_line.startswith("THOUGHT:"):
                    thought = line[line.upper().find("THOUGHT:")+8:].strip()
                elif upper_line.startswith("COMMAND:"):
                    cmd = line[line.upper().find("COMMAND:")+8:].strip()
                    if cmd:
                        commands.append(cmd)
                elif upper_line.startswith("DONE:"):
                    is_done = "TRUE" in upper_line

            # Display Thought
            if thought:
                console.print(Panel(Markdown(thought), title="[bold cyan]Thought Process[/bold cyan]", border_style="cyan"))
            else:
                # Fallback if the model didn't follow the format perfectly but still gave text
                console.print(Panel(Markdown(assistant_msg), title="[bold cyan]Agent Output[/bold cyan]", border_style="cyan"))

            if is_done:
                console.print("[bold green]Task completed![/bold green]")
                save_context(messages)
                break
                
            if commands:
                # Request user approval before executing
                commands_text = "\n".join([f"{i+1}. {cmd}" for i, cmd in enumerate(commands)])
                console.print(Panel(f"[bold yellow]Execute these commands?[/bold yellow]\n\n{commands_text}", title="[bold yellow]Approval Required[/bold yellow]", border_style="yellow"))
                approval = Prompt.ask("[bold yellow]Execute?[/bold yellow]", choices=["y", "n"], default="n")
                
                if approval.lower() != "y":
                    console.print("[bold red]Commands rejected by user.[/bold red]")
                    messages.append({"role": "user", "content": "Commands rejected by user. Please try a different approach or confirm if the task is complete."})
                else:
                    all_output = []
                    for i, command in enumerate(commands, 1):
                        console.print(f"\n[bold cyan]Executing command {i}/{len(commands)}[/bold cyan]")
                        output = execute_command(command)
                        all_output.append(output)
                        console.print(Panel(output, title="[bold white]Observation[/bold white]", border_style="white"))
                    
                    combined_output = "\n---\n".join(all_output)
                    messages.append({"role": "user", "content": f"Observations from executed commands:\n{combined_output}"})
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
