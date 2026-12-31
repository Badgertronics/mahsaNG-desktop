"""Tests for atomic storage, server deduplication/sorting, and AES-256-GCM encrypted backup/restore."""

import pytest

from mahsa.backup import BackupError, export_backup, restore_backup
from mahsa.models import ServerProfile, SubscriptionItem
from mahsa.storage import StorageManager


def test_storage_crud_dedupe_sort(tmp_path):
    st = StorageManager(tmp_path / "data")
    s1 = st.add_server(ServerProfile(remarks="Slow", address="1.1.1.1", port=443, latency_ms=500))
    s2 = st.add_server(ServerProfile(remarks="Fast", address="2.2.2.2", port=443, latency_ms=80))
    st.add_server(ServerProfile(remarks="Dup", address="2.2.2.2", port=443, latency_ms=80))
    st.add_server(ServerProfile(remarks="Bad", address="3.3.3.3", port=443, latency_ms=-1))

    assert st.delete_duplicate_servers() == 1
    assert st.delete_invalid_servers() == 1
    st.sort_servers_by_latency()
    assert [s.remarks for s in st.servers] == ["Fast", "Slow"]

    # Reload from disk
    st2 = StorageManager(tmp_path / "data")
    assert len(st2.servers) == 2
    assert st2.servers[0].id == s2.id
    assert st2.get_server(s1.id) is not None


def test_encrypted_backup_and_restore(tmp_path):
    st = StorageManager(tmp_path / "src")
    st.add_server(ServerProfile(remarks="BackupSrv", address="9.9.9.9", port=443))
    st.add_subscription(SubscriptionItem(remarks="Sub1", url="https://example.com/sub"))
    st.settings.language = "fa"
    st.routing.ads_block_enabled = True
    st.save_all()

    bak = tmp_path / "test.mahsabak"
    export_backup(st, bak, password="StrongPassword123!")

    dst = StorageManager(tmp_path / "dst")
    with pytest.raises(BackupError):
        restore_backup(dst, bak, password="WrongPassword")

    counts = restore_backup(dst, bak, password="StrongPassword123!")
    assert counts["servers"] == 1
    assert counts["subscriptions"] == 1
    assert dst.settings.language == "fa"
    assert dst.routing.ads_block_enabled is True
    assert dst.servers[0].remarks == "BackupSrv"
