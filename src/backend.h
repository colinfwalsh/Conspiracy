#pragma once

#include <QFileSystemWatcher>
#include <QObject>
#include <QTimer>
#include <QVariantList>

class FilePicker;

class Backend : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantList trees READ trees NOTIFY updated)
    Q_PROPERTY(QVariantMap selected READ selected NOTIFY updated)
    Q_PROPERTY(QString project READ project NOTIFY updated)
    Q_PROPERTY(QString socket READ socket NOTIFY updated)
    Q_PROPERTY(QString error READ error NOTIFY updated)
    Q_PROPERTY(QString changes READ changes NOTIFY changesReady)
    Q_PROPERTY(bool busy READ busy NOTIFY updated)
    Q_PROPERTY(QStringList providers READ providers NOTIFY updated)
    Q_PROPERTY(QVariantMap preview READ preview NOTIFY previewReady)
    Q_PROPERTY(QStringList recent READ recent NOTIFY updated)
public:
    explicit Backend(FilePicker *picker = nullptr);
    QVariantList trees() const { return m_trees; }
    QVariantMap selected() const;
    QString project() const;
    QString socket() const { return m_socket; }
    QString error() const { return m_error; }
    QString changes() const { return m_changes; }
    bool busy() const { return m_busy; }
    QStringList providers() const { return m_providers; }
    QVariantMap preview() const { return m_preview; }
    QStringList recent() const { return m_recent; }

    void start(const QString &path);
    Q_INVOKABLE void open(const QString &path);
    Q_INVOKABLE void browse();
    Q_INVOKABLE void choose(const QString &id);
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void launch(const QString &agent);
    Q_INVOKABLE void create(const QString &branch, const QString &task, const QString &agent, bool split);
    Q_INVOKABLE void route(const QString &task, const QString &agent);
    Q_INVOKABLE void stop();
    Q_INVOKABLE void terminal();
    Q_INVOKABLE void diff();
    Q_INVOKABLE void report(const QString &message);
signals:
    void updated();
    void changesReady();
    void previewReady();
    void created();

private:
    void load(const QString &path);
    void requestPreview();
    void action(const QStringList &args);
    void command(const QString &path, const QStringList &args, std::function<void(QByteArray, QString)> done);
    void watch(const QVariantMap &snapshot);

    FilePicker *m_picker;
    QFileSystemWatcher m_watcher;
    QTimer m_refresh;
    QVariantList m_trees;
    QStringList m_recent, m_providers;
    QVariantMap m_preview;
    QTimer m_debounce;
    QStringList m_pending;
    int m_previewRevision = 0;
    bool m_previewRunning = false;
    QString m_id, m_repo, m_socket, m_error, m_changes;
    bool m_busy = false, m_loading = false, m_again = false;
    int m_revision = 0, m_diffRevision = 0;
};
