"""Optional Modal smoke test with fixed synthetic input. Running can incur charges."""


def build():
    import modal

    app = modal.App("clinicalos-synthetic")
    image = modal.Image.debian_slim(python_version="3.12").pip_install(
        "transformers", "torch"
    )

    @app.function(image=image, timeout=600, max_containers=1, scaledown_window=10)
    def example():
        from transformers import pipeline

        return pipeline(
            "text-generation", model="Qwen/Qwen2.5-0.5B-Instruct", device=-1
        )("Synthetic scheduling inquiry. Reply callback.", max_new_tokens=5)

    return app, example


if __name__ == "__main__":
    import os

    if os.getenv("ALLOW_MODAL_COST") != "YES":
        raise SystemExit("Disabled. Check account billing first.")
    app, example = build()
    with app.run():
        print(example.remote())
