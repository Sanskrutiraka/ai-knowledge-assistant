import React, { useCallback, useState } from 'react';
import {
  StyleSheet,
  View,
  Text,
  FlatList,
  RefreshControl,
  TouchableOpacity,
} from 'react-native';
import { useFocusEffect, useRouter } from 'expo-router';
import { executeWithWakeupRetry, listTasks } from '../../services/api';
import { TaskItem, WakeupState } from '../../types/api';
import { ServerWakeupBanner } from '../../components/ServerWakeupBanner';
import { StateView } from '../../components/StateView';

export default function TasksScreen() {
  const router = useRouter();
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [wakeupState, setWakeupState] = useState<WakeupState>({
    isWaking: false,
    secondsElapsed: 0,
    message: '',
  });

  const loadTasks = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);

    try {
      const data = await executeWithWakeupRetry(
        () => listTasks(),
        (state) => setWakeupState(state)
      );
      setTasks(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load tasks');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      loadTasks();
    }, [loadTasks])
  );

  const renderTaskItem = ({ item }: { item: TaskItem }) => {
    return (
      <View style={styles.card}>
        <View style={styles.cardHeader}>
          <View style={styles.statusDot} />
          <Text style={styles.taskTitle}>{item.title}</Text>
        </View>

        {item.due_date && (
          <View style={styles.dueRow}>
            <Text style={styles.dueIcon}>📅</Text>
            <Text style={styles.dueText}>Due: {item.due_date}</Text>
          </View>
        )}

        {item.notes && (
          <Text style={styles.notesText}>{item.notes}</Text>
        )}

        <View style={styles.cardFooter}>
          <Text style={styles.taskId} numberOfLines={1}>
            ID: {item.task_id}
          </Text>
          <Text style={styles.createdDate}>
            Created: {new Date(item.created_at).toLocaleDateString()}
          </Text>
        </View>
      </View>
    );
  };

  return (
    <View style={styles.container}>
      <ServerWakeupBanner state={wakeupState} />

      <View style={styles.header}>
        <View>
          <Text style={styles.title}>Tasks</Text>
          <Text style={styles.subtitle}>
            Tasks created via MCP tools in agent chat conversations.
          </Text>
        </View>
        <TouchableOpacity
          style={styles.refreshButton}
          onPress={() => loadTasks(true)}
          activeOpacity={0.7}
        >
          <Text style={styles.refreshButtonText}>Refresh</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.listContainer}>
        <StateView
          loading={loading && !refreshing}
          loadingMessage="Loading tasks..."
          error={error}
          onRetry={() => loadTasks()}
          empty={!loading && tasks.length === 0}
          emptyMessage="No tasks found"
          emptySubtext="Ask the AI agent in the Chat tab: 'Create a task to review the annual leave policy tomorrow.'"
        >
          <FlatList
            data={tasks}
            keyExtractor={(item) => item.task_id}
            renderItem={renderTaskItem}
            contentContainerStyle={styles.listContent}
            refreshControl={
              <RefreshControl refreshing={refreshing} onRefresh={() => loadTasks(true)} />
            }
          />
        </StateView>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8fafc',
  },
  header: {
    backgroundColor: '#ffffff',
    padding: 16,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderBottomWidth: 1,
    borderBottomColor: '#e2e8f0',
  },
  title: {
    fontSize: 18,
    fontWeight: '700',
    color: '#0f172a',
  },
  subtitle: {
    fontSize: 12,
    color: '#64748b',
    marginTop: 2,
    maxWidth: 240,
  },
  refreshButton: {
    backgroundColor: '#eff6ff',
    borderWidth: 1,
    borderColor: '#bfdbfe',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 6,
  },
  refreshButtonText: {
    color: '#2563eb',
    fontSize: 12,
    fontWeight: '600',
  },
  listContainer: {
    flex: 1,
    paddingHorizontal: 16,
    paddingTop: 12,
  },
  listContent: {
    paddingBottom: 24,
  },
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 10,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.04,
    shadowRadius: 2,
    elevation: 1,
  },
  cardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  statusDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: '#10b981',
  },
  taskTitle: {
    flex: 1,
    fontSize: 15,
    fontWeight: '600',
    color: '#0f172a',
    lineHeight: 20,
  },
  dueRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    marginTop: 8,
    backgroundColor: '#f1f5f9',
    alignSelf: 'flex-start',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
  },
  dueIcon: {
    fontSize: 11,
  },
  dueText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#475569',
  },
  notesText: {
    fontSize: 13,
    color: '#64748b',
    marginTop: 6,
    lineHeight: 18,
  },
  cardFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 10,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: '#f8fafc',
  },
  taskId: {
    fontSize: 10,
    color: '#94a3b8',
    flex: 1,
  },
  createdDate: {
    fontSize: 11,
    color: '#94a3b8',
  },
});
