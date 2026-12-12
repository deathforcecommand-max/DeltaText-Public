"""Command-line scripts, syntax checks, and a persistent interactive console."""

import argparse
import sys
from pathlib import Path

from . import __version__
from .compiler import compile_source
from .errors import DeltaTextError
from .runtime import Interpreter


def positive_integer(value):
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("Use a positive whole number.") from None
    if number < 1:
        raise argparse.ArgumentTypeError("Use a positive whole number.")
    return number


def repl(*, input_fn=input, output_fn=print, error_fn=None, max_steps=100_000):
    if error_fn is None:
        error_fn = lambda message: print(message, file=sys.stderr)
    output_fn(f"DeltaText {__version__}. Enter :help for console commands.")
    engine = Interpreter(input_fn=input_fn, output_fn=output_fn, max_steps=max_steps)
    buffer = []
    pending_error = None
    legacy = False
    while True:
        try:
            line = input_fn("... " if buffer else "dt> ")
        except EOFError:
            if buffer:
                error_fn(str(pending_error))
                return 1
            return 0
        except KeyboardInterrupt:
            buffer.clear()
            pending_error = None
            output_fn("Instruction cancelled.")
            continue
        command = line.strip().lower()
        if command == ":abort":
            buffer.clear()
            pending_error = None
            output_fn("Pending instruction discarded.")
            continue
        if not buffer:
            if command == ":quit":
                return 0
            if command == ":help":
                output_fn(":quit exits; :reset clears variables; :abort discards pending code.\n"
                          "Periods are optional at line endings. Blocks and text can span several lines.\n"
                          ":mode legacy waits for periods; :mode auto runs complete instructions on Enter.")
                continue
            if command in (':mode legacy', ':mode auto'):
                legacy = command == ':mode legacy'
                output_fn('Console mode: '+('legacy (periods required).' if legacy else 'auto (optional periods).'))
                continue
            if command == ":reset":
                engine = Interpreter(input_fn=input_fn, output_fn=output_fn, max_steps=max_steps)
                output_fn("Variables cleared.")
                continue
        buffer.append(line)
        try:
            program = (compile_source("\n".join(buffer), "<console>", legacy=True) if legacy else
                       compile_source("\n".join(buffer), "<console>"))
        except KeyboardInterrupt:
            buffer.clear(); pending_error=None
            output_fn('Instruction cancelled.')
            continue
        except DeltaTextError as error:
            if error.incomplete:
                pending_error = error
                continue
            error_fn(str(error))
            buffer.clear()
            pending_error = None
            continue
        buffer.clear()
        pending_error = None
        try:
            engine.execute_program(program, "<console>")
        except DeltaTextError as error:
            error_fn(str(error))
        except KeyboardInterrupt:
            output_fn("Execution cancelled.")
        finally:
            program = None


def main(argv=None):
    parser = argparse.ArgumentParser(prog="deltatext", description="Run DeltaText programs or open the interactive console.")
    parser.add_argument("script", nargs="?", type=Path, help="a DeltaText .dt source file")
    parser.add_argument("--check", action="store_true", help="check syntax without executing instructions")
    parser.add_argument("--max-steps", type=positive_integer, default=100_000, help="execution step limit (default: 100000)")
    parser.add_argument("--version", action="version", version=f"DeltaText {__version__}")
    arguments = parser.parse_args(argv)
    if arguments.check and arguments.script is None:
        parser.error("--check requires a source file")
    try:
        if arguments.script is None:
            return repl(max_steps=arguments.max_steps)
        filename = str(arguments.script)
        try:
            with arguments.script.open("r", encoding="utf-8-sig", newline="") as stream:
                source = stream.read()
        except (OSError, UnicodeError, ValueError) as error:
            raise DeltaTextError(f"Could not read this source file: {error}.", filename=filename,
                                 suggestion="Check the source path, permissions, and UTF-8 encoding.") from None
        program = compile_source(source, filename)
        if arguments.check:
            print(f"Syntax OK: {filename}")
        else:
            Interpreter(base_directory=arguments.script.resolve().parent,
                        max_steps=arguments.max_steps).execute_program(program, filename)
        return 0
    except DeltaTextError as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Execution cancelled.", file=sys.stderr)
        return 130
    except (OSError, UnicodeError) as error:
        print(f"DeltaText Error.\n\nConsole input or output failed: {error}.", file=sys.stderr)
        return 1
