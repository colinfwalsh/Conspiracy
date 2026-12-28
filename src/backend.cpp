#include "backend.h"
#include "filepicker.h"

#include <QCoreApplication>
#include <QDir>
#include <QEventLoopLocker>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QProcess>
#include <QSettings>
#include <QStandardPaths>

Backend::Backend(FilePicker *picker) : m_picker(picker) {
    if (picker) {
        connect(picker, &FilePicker::openSelected, this, [this](const QUrl &url) { open(url.toLocalFile()); });
        connect(picker, &FilePicker::failed, this, &Backend::report);
    }
    m_debounce.setSingleShot(true);
    m_debounce.setInterval(400);
    connect(&m_debounce, &QTimer::timeout, this, &Backend::requestPreview);
    m_refresh.setSingleShot(true);
    m_refresh.setInterval(80);
    auto changed = [this] { m_refresh.start(); };
    connect(&m_watcher, &QFileSystemWatcher::directoryChanged, this, changed);
    connect(&m_watcher, &QFileSystemWatcher::fileChanged, this, changed);
    connect(&m_refresh, &QTimer::timeout, this, &Backend::refresh);
}

QVariantMap Backend::selected() const {
    for (const auto &entry : m_trees)
        if (entry.toMap()["id"] == m_id)
            return entry.toMap();
    return m_trees.value(0).toMap();
}

QString Backend::project() const {
    return m_repo == "/" ? m_repo : QFileInfo(m_repo).fileName();
}

void Backend::start(const QString &path) {
    m_recent = QSettings().value("recent").toStringList();
    load(path);
}

void Backend::open(const QString &path) {
    if (!path.isEmpty() && !m_busy)
        load(path);
}

void Backend::browse() {
    if (m_picker && !m_busy)
        m_picker->openFolder();
}

void Backend::report(const QString &message) {
    m_error = message;
    emit updated();
}

void Backend::command(const QString &path, const QStringList &args,
                      std::function<void(QByteArray, QString)> done) {
    auto *proc = new QProcess(this);
    // Keep mutations alive when the window closes mid-dispatch.
    auto hold = std::make_shared<QEventLoopLocker>();
    auto finish = [proc, done, hold](bool success) {
        const auto msg = QString::fromUtf8(proc->readAllStandardError()).trimmed();
        done(proc->readAllStandardOutput(), success ? QString() : msg.isEmpty() ? proc->errorString() : msg);
        proc->deleteLater();
    };
    connect(proc, &QProcess::errorOccurred, this, [finish](auto e) {
        if (e == QProcess::FailedToStart)
            finish(false);
    });
    connect(proc, &QProcess::finished, this,
            [finish](int code, auto status) { finish(status == QProcess::NormalExit && code == 0); });
    proc->start(QCoreApplication::applicationDirPath() + "/conspire", QStringList{"--repo", path} + args);
}

void Backend::watch(const QVariantMap &snapshot) {
    auto state = snapshot["watch"].toString();
    auto git = snapshot["gitdir"].toString();
    QStringList paths{state, state + "/changed"};
    if (!git.isEmpty())
        paths << git << git + "/HEAD" << git + "/worktrees" << git + "/refs/heads";
    for (const auto &entry : m_trees) {
        const auto ref = entry.toMap()["branch"].toString();
        if (!ref.isEmpty())
            paths << git + "/refs/heads/" + ref;
    }
    const auto existing = m_watcher.files() + m_watcher.directories();
    for (const auto &path : existing)
        if (!paths.contains(path))
            m_watcher.removePath(path);
    for (const auto &path : paths)
        if (!existing.contains(path) && QFileInfo::exists(path))
            m_watcher.addPath(path);
}

void Backend::load(const QString &path) {
    int revision = ++m_revision;
    m_loading = true;
    command(path, {"list"}, [this, path, revision](auto bytes, auto error) {
        if (revision != m_revision)
            return;
        m_loading = false;
        if (m_again) {
            m_again = false;
            m_refresh.start();
        }
        if (!error.isEmpty()) {
            report(error);
            return;
        }
        auto snapshot = QJsonDocument::fromJson(bytes).object().toVariantMap();
        auto entries = snapshot["trees"].toList();
        if (entries.isEmpty()) {
            report(tr("No directory found"));
            return;
        }
        const auto previous = m_repo;
        m_providers = snapshot["providers"].toStringList();
        m_trees = entries;
        m_repo = entries.first().toMap()["path"].toString();
        m_socket = snapshot["socket"].toString();
        if (previous != m_repo) {
            m_error.clear();
            m_recent.removeAll(m_repo);
            m_recent.prepend(m_repo);
            m_recent = m_recent.mid(0, 8);
            QSettings().setValue("recent", m_recent);
            m_id = QSettings().value("last/" + entries.first().toMap()["id"].toString()).toString();
            const auto absolute = QFileInfo(path).canonicalFilePath();
            for (const auto &entry : entries) {
                const auto folder = entry.toMap()["path"].toString();
                if (folder != m_repo && (absolute == folder || absolute.startsWith(folder + "/")))
                    m_id = entry.toMap()["id"].toString();
            }
        }
        m_id = selected()["id"].toString();
        const auto last = "last/" + entries.first().toMap()["id"].toString();
        if (QSettings().value(last).toString() != m_id)
            QSettings().setValue(last, m_id);
        watch(snapshot);
        emit updated();
    });
}

void Backend::refresh() {
    if (m_loading || m_busy) {
        m_again = true;
        return;
    }
    if (!m_repo.isEmpty())
        load(m_repo);
}

void Backend::choose(const QString &id) {
    if (id.isEmpty())
        return;
    m_id = id;
    QSettings().setValue("last/" + m_trees.first().toMap()["id"].toString(), id);
    emit updated();
}

void Backend::action(const QStringList &args) {
    if (m_busy || m_repo.isEmpty())
        return;
    m_busy = true;
    m_error.clear();
    emit updated();
    command(selected()["path"].toString(), args, [this](auto bytes, auto error) {
        m_busy = false;
        if (!error.isEmpty())
            report(error);
        else {
            const auto result = QJsonDocument::fromJson(bytes);
            const auto tree = result.isArray() ? result.array().at(0).toObject() : result.object();
            m_id = tree["id"].toString();
            emit created();
        }
        refresh();
    });
}

void Backend::launch(const QString &agent) { action({"start", m_id, agent}); }
void Backend::stop() { action({"stop", m_id}); }

void Backend::route(const QString &task, const QString &agent) {
    ++m_previewRevision;
    m_preview.clear();
    emit previewReady();
    m_debounce.stop();
    m_pending.clear();
    if (!task.trimmed().isEmpty()) {
        m_pending = {"route", task, agent};
        m_debounce.start();
    }
}

// Keep just the newest draft while the CPU classifier is warming up.
void Backend::requestPreview() {
    if (m_previewRunning || m_pending.isEmpty())
        return;
    m_previewRunning = true;
    command(selected()["path"].toString(), std::exchange(m_pending, {}),
            [this, revision = m_previewRevision](auto bytes, auto error) {
        m_previewRunning = false;
        if (revision == m_previewRevision) {
            m_preview = QJsonDocument::fromJson(bytes).object().toVariantMap();
            if (!error.isEmpty())
                m_preview.insert("error", error);
            emit previewReady();
        }
        if (!m_debounce.isActive())
            requestPreview();
    });
}

void Backend::create(const QString &branch, const QString &task, const QString &agent, bool split) {
    if (task.trimmed().isEmpty())
        action({"new", branch});
    else if (split)
        action({"dispatch", branch, task, agent});
    else if (branch.isEmpty())
        action({"work", m_id, task, agent});
    else
        action({"spawn", branch, task, agent});
}

void Backend::terminal() {
    const auto path = selected()["path"].toString();
    if (!QDir(path).exists() || path.isEmpty()) {
        report(tr("Directory missing"));
        return;
    }
    QString program = QStandardPaths::findExecutable("omarchy-launch-terminal");
    if (program.isEmpty())
        program = QStandardPaths::findExecutable("xdg-terminal-exec");
    if (program.isEmpty()) {
        report(tr("Could not launch the terminal"));
        return;
    }

    // A detached terminal can outlive both the navigator and its launching
    // shell. Keep its diagnostics separate and available in the user journal.
    QProcess launcher;
    launcher.setWorkingDirectory(path);
    launcher.setStandardInputFile(QProcess::nullDevice());
    const auto journal = QStandardPaths::findExecutable("systemd-cat");
    if (!journal.isEmpty() && QFileInfo::exists("/run/systemd/journal/stdout")) {
        launcher.setProgram(journal);
        launcher.setArguments({"--identifier=conspiracy-terminal", "--stderr-priority=warning",
                               "--", program, "--dir=" + path});
    } else {
        launcher.setProgram(program);
        launcher.setArguments({"--dir=" + path});
    }
    if (!launcher.startDetached())
        report(tr("Could not launch the terminal"));
}

void Backend::diff() {
    int revision = ++m_diffRevision;
    m_changes.clear();
    emit changesReady();
    command(selected()["path"].toString(), {"changes"}, [this, revision](auto bytes, auto error) {
        if (revision != m_diffRevision)
            return;
        m_changes = error.isEmpty() ? QJsonDocument::fromJson(bytes).object()["text"].toString() : error;
        if (m_changes.isEmpty())
            m_changes = tr("No uncommitted changes");
        emit changesReady();
    });
}
