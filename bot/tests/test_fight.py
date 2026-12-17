import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord

from bot.york.cogs import economy


def _player(player_id, name):
    return type(
        "FakeUser",
        (),
        {
            "id": player_id,
            "display_name": name,
            "mention": f"<@{player_id}>",
            "bot": False,
            "display_avatar": SimpleNamespace(url=f"https://example/{player_id}.png"),
        },
    )()


class FightBattleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.challenger = _player(1, "Challenger")
        self.opponent = _player(2, "Opponent")

    def test_turns_alternate_and_hp_stays_bounded(self):
        battle = economy._FightBattle(self.challenger, self.opponent)

        with (
            patch.object(economy.random, "choice", return_value=("quick jab", 20, 20)),
            patch.object(economy.random, "randint", return_value=20),
            patch.object(economy.random, "random", return_value=0.9),
        ):
            first = battle.play_turn()
            self.assertIn("Challenger", first)
            self.assertEqual(battle.hp, {1: 100, 2: 80})

            second = battle.play_turn()
            self.assertIn("Opponent", second)
            self.assertEqual(battle.hp, {1: 80, 2: 80})

        self.assertEqual(battle.turn, 2)
        self.assertTrue(all(0 <= hp <= 100 for hp in battle.hp.values()))
        self.assertEqual(battle.log, second)
        latest_log = battle.render().description.split("**Move log**\n", 1)[1]
        self.assertEqual(latest_log, second)
        self.assertNotIn(first, latest_log)

    def test_critical_hit_multiplies_damage_and_replaces_move_log(self):
        battle = economy._FightBattle(self.challenger, self.opponent)

        with (
            patch.object(economy.random, "choice", return_value=("quick jab", 20, 20)),
            patch.object(economy.random, "randint", return_value=20),
            patch.object(economy.random, "random", side_effect=(0.9, 0.05)),
        ):
            event = battle.play_turn()

        self.assertIn("CRITICAL HIT", event)
        self.assertIn("30 damage", event)
        self.assertEqual(battle.hp[self.opponent.id], 70)
        self.assertEqual(battle.log, event)

    def test_critical_overkill_clamps_hp_and_ends_the_fight(self):
        battle = economy._FightBattle(self.challenger, self.opponent)
        battle.hp[self.opponent.id] = 10

        with (
            patch.object(economy.random, "choice", return_value=("hook", 20, 20)),
            patch.object(economy.random, "randint", return_value=20),
            patch.object(economy.random, "random", side_effect=(0.9, 0.05)),
        ):
            event = battle.play_turn()

        self.assertIn("30 damage", event)
        self.assertEqual(battle.hp[self.opponent.id], 0)
        self.assertEqual(battle.winner_id, self.challenger.id)

    def test_hp_bar_clamps_to_starting_and_terminal_bounds(self):
        self.assertIn("100/100 HP", economy._FightBattle._health_bar(150))
        self.assertIn("0/100 HP", economy._FightBattle._health_bar(-10))

    def test_battle_starts_with_both_players_at_full_health(self):
        embed = economy._FightBattle(self.challenger, self.opponent).render()

        self.assertIn("Challenger", embed.description)
        self.assertIn("Opponent", embed.description)
        self.assertEqual(embed.description.count("100/100 HP"), 2)

    async def test_automated_fight_awards_winner_and_renders_terminal_log(self):
        battle = economy._FightBattle(self.challenger, self.opponent)
        profiles = {1: {"coins": 25}, 2: {"coins": 40}}
        data = {}
        edits = []

        async def record_edit(message, embed, **kwargs):
            edits.append(embed)

        with (
            patch.object(economy.random, "choice", return_value=("roundhouse kick", 20, 25)),
            patch.object(economy.random, "randint", side_effect=lambda low, high: high),
            patch.object(economy.random, "random", return_value=0.9),
            patch.object(economy.asyncio, "sleep", new_callable=AsyncMock) as sleep,
            patch.object(economy.v2, "edit", new_callable=AsyncMock, side_effect=record_edit),
            patch.object(economy, "_load", return_value=data),
            patch.object(economy, "_profile", side_effect=lambda _, player_id: profiles[player_id]),
            patch.object(economy, "_grant_xp") as grant_xp,
            patch.object(economy, "_save") as save,
        ):
            await economy.Economy._run_fight(
                economy.Economy.__new__(economy.Economy),
                object(),
                battle,
            )

        self.assertEqual(battle.winner_id, self.challenger.id)
        self.assertEqual(battle.hp[self.opponent.id], 0)
        self.assertEqual(battle.turn, 7)
        self.assertTrue(all(0 <= hp <= 100 for hp in battle.hp.values()))
        self.assertEqual(profiles[1]["coins"], 525)
        self.assertEqual(profiles[2]["coins"], 40)
        grant_xp.assert_called_once_with(profiles[1], 15)
        save.assert_called_once_with(data)
        self.assertEqual(sleep.await_count, 7)
        self.assertEqual(len(edits), 7)
        self.assertIn("Wins!", edits[-1].title)
        self.assertIn("Move log", edits[-1].description)
        self.assertIn("roundhouse kick", edits[-1].description)
        self.assertIn("0/100 HP", edits[-1].description)

    async def test_player_already_fighting_cannot_start_another_challenge(self):
        cog = economy.Economy.__new__(economy.Economy)
        cog._active_fight_players = {self.challenger.id}
        cog._fight_tasks = set()
        ctx = SimpleNamespace(author=self.challenger)
        with (
            patch.object(economy.v2, "warn", return_value=object()),
            patch.object(economy.v2, "send", new_callable=AsyncMock) as send,
        ):
            await economy.Economy.fight.callback(cog, ctx, self.opponent)

        send.assert_awaited_once()
        self.assertEqual(cog._active_fight_players, {self.challenger.id})

    async def test_declined_challenge_stops_without_accepting(self):
        view = economy._FightView(self.challenger.id, self.opponent.id)
        interaction = SimpleNamespace(response=SimpleNamespace(defer=AsyncMock()))

        await view._on_decline(interaction)

        interaction.response.defer.assert_awaited_once()
        self.assertFalse(view.accepted)
        self.assertTrue(view.is_finished())

    async def test_cancellation_releases_both_player_reservations(self):
        cog = economy.Economy.__new__(economy.Economy)
        cog._active_fight_players = set()
        cog._fight_tasks = set()
        ctx = SimpleNamespace(author=self.challenger)
        waiting = asyncio.Event()

        class BlockingView:
            accepted = None

            async def wait(self):
                waiting.set()
                await asyncio.Event().wait()

            def stop(self):
                self.stopped = True

        view = BlockingView()
        with (
            patch.object(economy, "_FightView", return_value=view),
            patch.object(economy.v2, "build", return_value=object()),
            patch.object(economy.v2, "send", new_callable=AsyncMock, return_value=object()),
        ):
            task = asyncio.create_task(
                economy.Economy.fight.callback(cog, ctx, self.opponent)
            )
            await waiting.wait()
            self.assertEqual(cog._active_fight_players, {1, 2})
            self.assertIn(task, cog._fight_tasks)

            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        self.assertEqual(cog._active_fight_players, set())
        self.assertEqual(cog._fight_tasks, set())
        self.assertTrue(view.stopped)

    async def test_missing_or_expired_message_does_not_stop_battle_or_reward(self):
        battle = economy._FightBattle(self.challenger, self.opponent)
        profiles = {1: {"coins": 0}, 2: {"coins": 0}}
        data = {}

        with (
            patch.object(economy.random, "choice", return_value=("jab", 100, 100)),
            patch.object(economy.random, "randint", side_effect=lambda low, high: high),
            patch.object(economy.random, "random", return_value=0.9),
            patch.object(economy.asyncio, "sleep", new_callable=AsyncMock),
            patch.object(economy.v2, "edit", new_callable=AsyncMock, side_effect=discord.NotFound(
                response=type("Response", (), {"status": 404, "reason": "Not Found"})(),
                message="expired",
            )),
            patch.object(economy, "_load", return_value=data),
            patch.object(economy, "_profile", side_effect=lambda _, player_id: profiles[player_id]),
            patch.object(economy, "_grant_xp"),
            patch.object(economy, "_save"),
        ):
            await economy.Economy._run_fight(
                economy.Economy.__new__(economy.Economy),
                object(),
                battle,
            )

        self.assertIsNotNone(battle.winner_id)
        self.assertEqual(sum(profile["coins"] for profile in profiles.values()), 500)


if __name__ == "__main__":
    unittest.main()
