# Blockliner: docs/examples/kivy_calculator.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A small Kivy calculator to try Blockliner's Kivy import (File > Import Code > Open as UI window)."""

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.button import Button
from kivy.uix.label import Label


class CalcApp(App):
    title = "Kivy Calculator"

    def build(self):
        root = BoxLayout(orientation='vertical', padding=10, spacing=10)
        self.display = Label(text='', font_size=40, size_hint_y=None, height=80)
        root.add_widget(self.display)
        keys = GridLayout(cols=4, spacing=5)
        keys.add_widget(Button(text='7', on_press=self.press))
        keys.add_widget(Button(text='8', on_press=self.press))
        keys.add_widget(Button(text='9', on_press=self.press))
        keys.add_widget(Button(text='/', on_press=self.press))
        keys.add_widget(Button(text='4', on_press=self.press))
        keys.add_widget(Button(text='5', on_press=self.press))
        keys.add_widget(Button(text='6', on_press=self.press))
        keys.add_widget(Button(text='*', on_press=self.press))
        keys.add_widget(Button(text='1', on_press=self.press))
        keys.add_widget(Button(text='2', on_press=self.press))
        keys.add_widget(Button(text='3', on_press=self.press))
        keys.add_widget(Button(text='-', on_press=self.press))
        keys.add_widget(Button(text='C', on_press=self.clear, background_color=(1, 0.4, 0.4, 1)))
        keys.add_widget(Button(text='0', on_press=self.press))
        keys.add_widget(Button(text='=', on_press=self.equals))
        keys.add_widget(Button(text='+', on_press=self.press))
        root.add_widget(keys)
        return root

    def press(self, instance):
        self.display.text += instance.text

    def clear(self, instance):
        self.display.text = ''

    def equals(self, instance):
        try:
            self.display.text = str(eval(self.display.text))
        except Exception:
            self.display.text = 'error'


CalcApp().run()
