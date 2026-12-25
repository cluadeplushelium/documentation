"""Sublime Text entry points for Total Text Tools."""
import sublime
import sublime_plugin

from .ttt.engine import statistics, transform


TOOLS = (
    ("title", "title_case_converter", "Title Case"),
    ("upper", "upper_case_converter", "Uppercase Words"),
    ("lower", "lower_case_converter", "Lowercase Words"),
    ("dot_title", "title_case_remove_dotte_converter", "Title from Dots"),
    ("stats", "text_statistics_converter", "Text Statistics"),
    ("language", "title_case_remove_word_converter", "Title without Language Names"),
    ("camel", "camel_case_converter", "camelCase"),
    ("snake", "snake_case_converter", "snake_case"),
    ("kebab", "kebab_case_converter", "kebab-case"),
    ("pascal", "pascal_case_converter", "PascalCase"),
    ("constant", "screaming_snake_case_converter", "SCREAMING_SNAKE_CASE"),
    ("leet", "leet_speak_converter", "Leetspeak"),
    ("inverse", "inverse_case_converter", "Invert Case"),
    ("space", "space_to_underscore_converter", "Whitespace to Underscores"),
    ("dot", "dot_to_underscore_converter", "Dots to Underscores"),
    ("variable", "to_variable_converter", "Variable Name"),
    ("scope", "remove_any_from_words_converter", "Clean Scope Names"),
    ("upper_raw", "ttt_upper_raw", "Uppercase (Keep Formatting)"),
    ("lower_raw", "ttt_lower_raw", "Lowercase (Keep Formatting)"),
    ("path", "ttt_path", "path/case"),
    ("dotted", "ttt_dotted", "dot.case"),
    ("sort", "ttt_sort", "Sort Lines"),
    ("unique", "ttt_unique", "Remove Duplicate Lines"),
    ("trim", "ttt_trim", "Trim Line Ends"),
    ("nfc", "ttt_nfc", "Normalize Unicode (NFC)"),
    ("split", "ttt_split", "New Line After Literal…"),
)


def state(view):
    return view.change_count(), tuple((r.a, r.b) for r in view.sel())


def selected(view):
    return [r for r in view.sel() if not r.empty()]


def notice(message):
    sublime.status_message("Total Text Tools | " + message)


def current(view, snapshot):
    if view.is_valid() and state(view) == snapshot:
        return True
    notice("Text or selection changed. Run the tool again.")
    return False


def report(view, regions, settings):
    window = view.window()
    if not window:
        return
    texts = [view.substr(r) for r in regions] if regions else [view.substr(sublime.Region(0, view.size()))]
    speed = settings.get("words_per_minute", 200)

    def display(result):
        if not window.is_valid():
            return
        output = window.new_file()
        output.set_name("Total Text Tools — Statistics")
        output.set_scratch(True)
        output.run_command("append", {"characters": result})
        output.set_read_only(True)

    def compute():
        try:
            result = statistics(texts, speed)
        except ValueError as exc:
            sublime.set_timeout(lambda message=str(exc): notice(message))
            return
        sublime.set_timeout(lambda: display(result))

    sublime.set_timeout_async(compute)


class _Conversion:
    def is_enabled(self, **kwargs):
        return self.operation == "stats" or (
            not self.view.is_read_only() and any(not r.empty() for r in self.view.sel()))

    def run(self, edit, delimiter=None, level=None):
        view = self.view
        regions = selected(view)
        settings = sublime.load_settings("TOTAL_TEXT_TOOLS.sublime-settings")
        if self.operation == "stats":
            report(view, regions, settings)
            return
        if not regions or view.is_read_only():
            notice("Select editable text first.")
            return
        if self.operation == "split" and delimiter is None:
            snapshot = state(view)

            def submit(value):
                if current(view, snapshot):
                    view.run_command("ttt_split", {"delimiter": value})

            if view.window():
                view.window().show_input_panel("New line after literal", "", submit, None, None)
            return
        if level is None:
            level = settings.get("leet_level", 1)
        changes = []
        try:
            for region in regions:
                before = view.substr(region)
                after = transform(before, self.operation, level, delimiter)
                if before != after:
                    changes.append((region, after))
        except ValueError as exc:
            notice(str(exc))
            return
        for region, after in reversed(changes):
            view.replace(edit, region, after)
        if not changes:
            notice("No changes.")


class TttChooseCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        view = self.view
        window = view.window()
        if not window:
            return
        snapshot = state(view)
        regions = selected(view)
        editable = regions and not view.is_read_only()
        choices = [tool for tool in TOOLS if editable or tool[0] == "stats"]
        sample = ""
        if editable:
            first = regions[0]
            sample = view.substr(sublime.Region(first.begin(), min(first.end(), first.begin() + 120)))
        level = sublime.load_settings("TOTAL_TEXT_TOOLS.sublime-settings").get("leet_level", 1)
        items = []
        for op, command, label in choices:
            if op == "stats":
                hint = "Analyze selections" if regions else "Analyze the document"
            elif op == "split":
                hint = "Enter a literal separator"
            else:
                try:
                    hint = transform(sample, op, level).replace("\r", "").replace("\n", " ↵ ")
                    hint = hint or "(empty result)"
                except ValueError as exc:
                    hint = str(exc)
            items.append([label, hint])

        def choose(index):
            if index >= 0 and current(view, snapshot):
                view.run_command(choices[index][1])

        window.show_quick_panel(items, choose)


class TitleCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "title"


class UpperCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "upper"


class LowerCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "lower"


class TitleCaseRemoveDotteConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "dot_title"


class TextStatisticsConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "stats"


class TitleCaseRemoveWordConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "language"


class CamelCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "camel"


class SnakeCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "snake"


class KebabCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "kebab"


class PascalCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "pascal"


class ScreamingSnakeCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "constant"


class LeetSpeakConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "leet"


class InverseCaseConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "inverse"


class SpaceToUnderscoreConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "space"


class DotToUnderscoreConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "dot"


class ToVariableConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "variable"


class RemoveAnyFromWordsConverterCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "scope"


class TttUpperRawCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "upper_raw"


class TttLowerRawCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "lower_raw"


class TttPathCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "path"


class TttDottedCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "dotted"


class TttSortCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "sort"


class TttUniqueCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "unique"


class TttTrimCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "trim"


class TttNfcCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "nfc"


class TttSplitCommand(_Conversion, sublime_plugin.TextCommand):
    operation = "split"

