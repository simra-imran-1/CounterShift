from argparse import Namespace


def test_module_launcher_uses_play_path(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from countershift import __main__ as launcher
    import countershift.render.app as app_module

    class FakeApp:
        def __init__(self, cfg, **kwargs):
            self.cfg = cfg
            self.kwargs = kwargs

        def run(self):
            return object()

    monkeypatch.setattr(app_module, "App", FakeApp)
    args = Namespace(
        config="base", difficulty="easy", boss_hp=100.0, player_hp=50.0,
        seed=3, policy="debug", record=False, no_record=True, fresh=True,
    )
    assert launcher._cmd_play(args) == 0
