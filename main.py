"""Entry point for the Trump Game Collection (Desktop & pygbag WebAssembly)."""

from __future__ import annotations

import asyncio
import sys

import pygame

from core.rules_modal import RulesModal
from core.scene import Scene
from core.sound import SoundManager
from core.ui import SCREEN_H, SCREEN_W, CardUI
from games.blackjack.scene import BlackjackScene
from games.daifugo.scene import DaifugoScene
from games.menu import MenuScene
from games.solitaire.scene import SolitaireScene

FPS = 60


class TrumpCollectionApp:
    """Thin scene-routing shell hosting Menu, Daifugo, Solitaire, and Blackjack."""

    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("トランプゲーム コレクション — 大富豪・ソリティア・ブラックジャック")
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        self.clock = pygame.time.Clock()

        self.ui_kit = CardUI(SCREEN_W, SCREEN_H)
        self.sound = SoundManager()
        self.rules_modal = RulesModal(self.ui_kit)

        self.scenes: dict[str, Scene] = {
            "menu": MenuScene(self),
            "daifugo": DaifugoScene(self),
            "solitaire": SolitaireScene(self),
            "blackjack": BlackjackScene(self),
        }
        self.current_key: str = "menu"
        self.current_scene: Scene = self.scenes[self.current_key]
        self.running: bool = True

    def switch_to(self, scene_key: str) -> None:
        if scene_key not in self.scenes:
            return
        self.rules_modal.close()
        self.current_scene.on_exit()
        self.current_key = scene_key
        self.current_scene = self.scenes[scene_key]
        self.current_scene.on_enter()
        self.sound.play("select" if scene_key == "menu" else "play")

    def open_rules(self, tab: str, show_tabs: bool = False) -> None:
        self.sound.play("select")
        self.rules_modal.open(tab, show_tabs=show_tabs)

    def quit_app(self) -> None:
        self.running = False

    async def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            self._handle_events()
            if not self.rules_modal.is_open:
                self.current_scene.update(dt)

            mouse_pos = pygame.mouse.get_pos()
            self.current_scene.render(self.screen, mouse_pos)
            if self.rules_modal.is_open:
                self.rules_modal.render(self.screen, mouse_pos)

            pygame.display.flip()
            await asyncio.sleep(0)

        if sys.platform != "emscripten":
            pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    self.sound.toggle_mute()
                    continue
                if event.key == pygame.K_F1:
                    if self.rules_modal.is_open:
                        self.rules_modal.close()
                        self.sound.play("select")
                    else:
                        self.open_rules(
                            self.current_scene.rules_tab,
                            show_tabs=self.current_scene.show_rules_tabs,
                        )
                    continue

            if self.rules_modal.is_open:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self.rules_modal.close()
                    self.sound.play("select")
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.rules_modal.handle_click(event.pos):
                        self.sound.play("select")
                continue

            self.current_scene.handle_event(event)


async def main() -> None:
    app = TrumpCollectionApp()
    await app.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        if sys.platform != "emscripten":
            pygame.quit()
            sys.exit(0)
