import sys

if __name__ == "__main__":
    if sys.argv[1:] == ["--apply-update"]:
        from termometri.update_install import helper_main

        raise SystemExit(helper_main())

    # Entrambi i controlli verificano anche guida, logo e contatti nel pacchetto.
    # Solo --self-test-ble richiede un annuncio reale, senza scaricare lo storico.
    if sys.argv[1:] in (["--self-test"], ["--self-test-ble"]):
        from termometri.diagnostics import run

        raise SystemExit(run(radio=sys.argv[1] == "--self-test-ble"))

    from termometri.app import main

    raise SystemExit(main())
