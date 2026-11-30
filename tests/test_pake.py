import pytest

from eclip.pake import PakeKeys, PakeSession, Role


def exchange(
    sender_code: str,
    receiver_code: str,
) -> tuple[PakeSession, PakeSession, PakeKeys, PakeKeys]:
    sender = PakeSession(sender_code, Role.SENDER)
    receiver = PakeSession(receiver_code, Role.RECEIVER)
    sender_message = sender.start()
    receiver_message = receiver.start()
    sender_keys = sender.finish(receiver_message)
    receiver_keys = receiver.finish(sender_message)
    return sender, receiver, sender_keys, receiver_keys


def test_matching_code_derives_keys_and_confirms_both_roles() -> None:
    sender, receiver, sender_keys, receiver_keys = exchange("7-guitar-orbit", "7-guitar-orbit")

    assert sender_keys.payload_key == receiver_keys.payload_key
    assert sender_keys.confirmation_key == receiver_keys.confirmation_key
    assert sender_keys.payload_key != sender_keys.confirmation_key
    assert sender.verify_confirmation(Role.RECEIVER, receiver.confirmation())
    assert receiver.verify_confirmation(Role.SENDER, sender.confirmation())


def test_wrong_code_fails_key_confirmation() -> None:
    sender, receiver, _, _ = exchange("7-guitar-orbit", "7-orbit-guitar")

    assert not sender.verify_confirmation(Role.RECEIVER, receiver.confirmation())
    assert not receiver.verify_confirmation(Role.SENDER, sender.confirmation())


def test_nameplate_is_bound_to_derived_keys() -> None:
    sender, receiver, _, _ = exchange("7-guitar-orbit", "8-guitar-orbit")

    assert not sender.verify_confirmation(Role.RECEIVER, receiver.confirmation())


def test_invalid_code_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown word"):
        PakeSession("7-guitar-notaword", Role.SENDER)


def test_exchange_methods_enforce_session_order() -> None:
    session = PakeSession("7-guitar-orbit", Role.SENDER)

    with pytest.raises(RuntimeError, match="has not started"):
        session.finish(b"")
    with pytest.raises(RuntimeError, match="has not finished"):
        session.confirmation()

    session.start()
    with pytest.raises(RuntimeError, match="already started"):
        session.start()
