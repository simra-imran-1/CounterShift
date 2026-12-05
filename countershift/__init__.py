"""CounterShift — an adaptive boss fight where the boss learns to counter your style.

A 2D top-down arena fight (Pygame) in which a boss observes how you play, labels your
fighting style in real time, and picks the counter-strategy that best punishes it —
using rules, a multi-armed bandit, or tabular Q-learning. Built as a CS-272 AI project.

Architecture at a glance
    core/         config, clock, rng, events, arena, shared types
    entities/     player, boss, projectiles, input intents
    combat/       boss modes (FSM), hit resolution, spawn
    telemetry/    sliding-window features, behavior tracker, fight logs
    modeling/     player-style classifier (rules / k-means / supervised)
    policy/       adaptation layer (rule table / bandit / Q-learning) + fairness guards
    play/         fight orchestrator, sessions, scripted bots, replay
    render/       pygame only lives here: theme, arena view, HUD, FX, app
    evaluation/   headless sweeps, metrics, report figures
    persistence/  versioned artifact store

Golden rules
    1. Simulation is pure and pygame-free; rendering is a read-only consumer.
    2. Nothing but combat/resolution writes to hp.
    3. The AI influences the world through exactly one call: boss.set_mode().
    4. Everything temporal is in seconds; the sim runs on a fixed timestep.
    5. Every number the HUD shows is a number the code uses.
"""

__version__ = "0.1.0"
__all__ = ["__version__"]
