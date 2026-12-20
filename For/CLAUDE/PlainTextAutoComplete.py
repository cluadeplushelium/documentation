import sublime
import sublime_plugin
import json
import os
from os.path import join, dirname, exists, isabs

COMPLETIONS_KEY = 'PlainTextAutoComplete'

def _completion_items(data):
    if not isinstance(data, dict):
        return None
    values = data.get(COMPLETIONS_KEY)
    if isinstance(values, list):
        return values
    if isinstance(values, dict):
        return [item for category in values.values() if isinstance(category, list) for item in category]
    return None

def _group_completion_items(items):
    categories = {}
    for item in items:
        if not item:
            continue
        completion = str(item)
        category_key = completion[:2].lower()
        category = categories.setdefault(category_key, [])
        if completion not in category:
            category.append(completion)
    return categories

class PlainTextAutoCompleteCommand(sublime_plugin.EventListener):
    """
    Provides word completions for plain text files based on a custom JSON file.
    """
    def __init__(self):
        self.completion_categories = {}
        self.settings = {}
        self.load_settings()
        self.load_completions()

    def load_settings(self):
        """Load plugin settings from the settings file."""
        settings = sublime.load_settings('PlainTextAutoComplete.sublime-settings')
        self.settings = {
            'min_word_length': settings.get('min_word_length', 2),
            'case_sensitive': settings.get('case_sensitive', False),
            'insert_selected_text': settings.get('insert_selected_text', True),
            'auto_trigger': settings.get('auto_trigger', True),
            'completion_delay': settings.get('completion_delay', 0),
            'json_file_path': settings.get('json_file_path', 'PlainTextAutoComplete.json'),
            'enabled_for_scopes': settings.get('enabled_for_scopes', ['.text.plain', 'text.plain', 'plain-text', 'txt', 'text']),
            'disabled_in_comments': settings.get('disabled_in_comments', True),
            'sort_completions': settings.get('sort_completions', True),
            'add_trailing_character': settings.get('add_trailing_character', ''),
            'custom_styles': settings.get('custom_styles', {})
        }
        
        # Register for settings changes
        settings.add_on_change('reload', self.load_settings)

    def load_completions(self):
        """Load completions from the JSON file."""
        self.completion_categories = {}
        try:
            # Try to load from multiple locations
            json_file = self.settings['json_file_path']
            json_path = None
            
            # Check if path is absolute
            if isabs(json_file):
                if exists(json_file):
                    json_path = json_file
            else:
                # Look in plugin directory first (since your JSON is stored there)
                plugin_dir = join(sublime.packages_path(), 'PlainTextAutoComplete')
                plugin_path = join(plugin_dir, json_file)
                
                # Look in Packages/User directory next
                user_dir = join(sublime.packages_path(), 'User')
                user_path = join(user_dir, json_file)
                
                # Also check for the file in the sublime-package (packaged plugin)
                resource_path = f'Packages/PlainTextAutoComplete/{json_file}'
                has_resource = resource_path in sublime.find_resources(json_file)
                
                # Check paths in order of priority
                if exists(plugin_path):
                    json_path = plugin_path
                elif exists(user_path):
                    json_path = user_path
                elif has_resource:
                    content = sublime.load_resource(resource_path)
                    try:
                        data = json.loads(content)
                        if self._load_completion_data(data):
                            count = sum(len(items) for items in self.completion_categories.values())
                            print(f"PlainTextAutoComplete: Loaded {count} completions from {resource_path}")
                            return
                        print("PlainTextAutoComplete: Invalid JSON structure in resource. Expected 'PlainTextAutoComplete' category data.")
                    except Exception as e:
                        print(f"PlainTextAutoComplete: Error parsing resource JSON: {e}")
            
            if json_path:
                with open(json_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                    if self._load_completion_data(data):
                        count = sum(len(items) for items in self.completion_categories.values())
                        print(f"PlainTextAutoComplete: Loaded {count} completions from {json_path}")
                    else:
                        print("PlainTextAutoComplete: Invalid JSON structure. Expected 'PlainTextAutoComplete' category data.")
                        self.completion_categories = {}
            else:
                print(f"PlainTextAutoComplete: JSON file not found at {json_file}")
                print(f"Searched in: {plugin_dir} and {user_dir}")
                self.completion_categories = {}
                
        except json.JSONDecodeError as je:
            print(f"PlainTextAutoComplete: Invalid JSON format: {je}")
            self.completion_categories = {}
        except Exception as e:
            print(f"PlainTextAutoComplete: Error loading completions: {e}")
            self.completion_categories = {}

    def _load_completion_data(self, data):
        """Load legacy lists or category maps into a normalized category map."""
        items = _completion_items(data)
        if items is None:
            return False
        self.completion_categories = _group_completion_items(items)
        if self.settings['sort_completions']:
            for category in self.completion_categories.values():
                category.sort(key=str.casefold)
        return True

    def on_query_completions(self, view, prefix, locations):
        """
        Return completions based on the current prefix.
        This method is called when Sublime Text wants to show completions.
        """
        # Check if we should provide completions
        if not self._should_complete(view):
            return None
            
        # Check minimum length requirement
        if len(prefix) < self.settings['min_word_length']:
            return None
            
        completions = []
        prefix_lower = prefix.casefold()
        if len(prefix) >= 2:
            candidates = self.completion_categories.get(prefix[:2].lower(), ())
        else:
            candidates = (
                item
                for category_key, items in self.completion_categories.items()
                if category_key.startswith(prefix.lower())
                for item in items
            )
        
        for item in candidates:
            # Apply case sensitivity setting
            if self.settings['case_sensitive']:
                if not item.startswith(prefix):
                    continue
            else:
                if not item.casefold().startswith(prefix_lower):
                    continue
                
            # Format completion with any trailing character
            completion_text = item + self.settings['add_trailing_character']
            
            # Create the completion tuple
            completions.append(
                sublime.CompletionItem(
                    trigger=item,
                    completion=completion_text,
                    kind=sublime.KIND_AMBIGUOUS,
                    annotation="Plain Text",
                    details="Auto-completion from PlainTextAutoComplete.json"
                )
            )
            
        # Return completions with flags
        flags = 0
        if not self.settings['case_sensitive']:
            flags |= sublime.INHIBIT_WORD_COMPLETIONS
            
        return sublime.CompletionList(completions, flags)

    def _should_complete(self, view):
        """Determine if completions should be shown based on settings."""
        # Check if completions are empty
        if not self.completion_categories:
            return False
            
        # Check if auto-trigger is disabled
        if not self.settings['auto_trigger']:
            return False
            
        # Check if we're in a plain text file based on scope settings
        if not view.sel() or len(view.sel()) == 0:
            return False
            
        # Get the scope at the cursor position
        cursor_position = view.sel()[0].b
        scope = view.scope_name(cursor_position)
        
        # Check against enabled scopes
        enabled = False
        for enabled_scope in self.settings['enabled_for_scopes']:
            if enabled_scope in scope:
                enabled = True
                break
                
        # Also check the syntax file name, which is more reliable for plain text detection
        syntax = view.settings().get('syntax', '').lower()
        if 'plain text' in syntax or 'text.plain' in syntax:
            enabled = True
            
        # Check the file extension as a fallback
        file_name = view.file_name()
        if file_name and file_name.lower().endswith(('.txt', '.text')):
            enabled = True
            
        if not enabled:
            return False
            
        # Check if we're in a comment and should be disabled
        if self.settings['disabled_in_comments'] and 'comment' in scope:
            return False
            
        return True

    def on_modified(self, view):
        """Trigger completions after modification if auto_trigger is enabled."""
        if not self._should_complete(view):
            return
            
        # Get the position of the cursor
        sel = view.sel()[0]
        
        # Get the character before the cursor
        if sel.a > 0:
            char_before = view.substr(sublime.Region(sel.a - 1, sel.a))
            
            # Trigger completions if we're typing a word
            if char_before.isalnum() or char_before == '_':
                # Use a timeout to avoid flickering
                if self.settings['completion_delay'] > 0:
                    sublime.set_timeout(
                        lambda: view.run_command('auto_complete'),
                        self.settings['completion_delay']
                    )
                else:
                    view.run_command('auto_complete')


class ReloadPlainTextAutoCompleteCommand(sublime_plugin.TextCommand):
    """
    Command to manually reload the completions list.
    Can be bound to a key or called from the command palette.
    """
    def run(self, edit):
        reloaded = False
        # Find all instances of our listener
        for window in sublime.windows():
            for view in window.views():
                for listener in sublime_plugin.event_listeners_for_view(view):
                    if isinstance(listener, PlainTextAutoCompleteCommand):
                        listener.load_settings()  # Also reload settings
                        listener.load_completions()
                        reloaded = True
        
        if reloaded:
            sublime.status_message("Plain Text AutoComplete: Reloaded completions")
        else:
            # If no existing listener found, create one and load completions
            listener = PlainTextAutoCompleteCommand()
            listener.load_completions()
            sublime.status_message("Plain Text AutoComplete: Created new listener and loaded completions")


class AddWordToCompletionsCommand(sublime_plugin.TextCommand):
    """
    Command to add the selected word to completions.
    Can be bound to a key or called from the command palette.
    """
    def run(self, edit):
        # Get the selected text
        selections = self.view.sel()
        if len(selections) == 0 or selections[0].empty():
            sublime.status_message("Please select a word to add")
            return
            
        # Get the selected text
        selected_text = self.view.substr(selections[0]).strip()
        if not selected_text:
            sublime.status_message("Selection is empty")
            return
            
        try:
            # Find settings
            settings = sublime.load_settings('PlainTextAutoComplete.sublime-settings')
            json_file_path = settings.get('json_file_path', 'PlainTextAutoComplete.json')
            
            # Determine where to save the JSON file
            if isabs(json_file_path):
                save_path = json_file_path
            else:
                # Try to find existing file
                plugin_dir = join(sublime.packages_path(), 'PlainTextAutoComplete')
                plugin_path = join(plugin_dir, json_file_path)
                
                user_dir = join(sublime.packages_path(), 'User')
                user_path = join(user_dir, json_file_path)
                
                if exists(plugin_path):
                    save_path = plugin_path
                elif exists(user_path):
                    save_path = user_path
                else:
                    # Default to User directory if not found
                    save_path = user_path
                    
                    # Ensure User directory exists
                    if not exists(user_dir):
                        os.makedirs(user_dir)
            
            # Load and normalize existing category data.
            categories = {}
            if exists(save_path):
                with open(save_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                existing_items = _completion_items(data)
                if existing_items is None:
                    raise ValueError("Invalid completion data; expected a list or category map.")
                categories = _group_completion_items(existing_items)
            
            # Add the word under its first-two-character category.
            category_key = selected_text[:2].lower()
            category = categories.setdefault(category_key, [])
            if selected_text in category:
                sublime.status_message(f"'{selected_text}' already exists in completions")
                return
            
            category.append(selected_text)
            if settings.get('sort_completions', True):
                for items in categories.values():
                    items.sort(key=str.casefold)
            categories = dict(sorted(categories.items()))
            
            # Save the updated category map.
            with open(save_path, 'w', encoding='utf-8') as f:
                json.dump({COMPLETIONS_KEY: categories}, f, indent=4, ensure_ascii=False)
                f.write('\n')
            
            # Reload completions in all views.
            self.view.run_command('reload_plain_text_auto_complete')
            sublime.status_message(f"Added '{selected_text}' to completions")
                
        except Exception as e:
            sublime.error_message(f"Error adding word to completions: {e}")
            print(f"PlainTextAutoComplete: Error adding word to completions: {e}")
