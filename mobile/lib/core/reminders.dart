import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_timezone/flutter_timezone.dart';
import 'package:timezone/data/latest.dart' as tzdata;
import 'package:timezone/timezone.dart' as tz;

/// Daily local reminders (water and habits). Inexact alarms: no special permission needed.
class Reminders {
  Reminders._();
  static final instance = Reminders._();
  final _plugin = FlutterLocalNotificationsPlugin();
  bool _ready = false;

  static const _waterBase = 100; // ids 100..119
  static const _habitBase = 200; // ids 200..299

  Future<void> init() async {
    if (_ready) return;
    tzdata.initializeTimeZones();
    try {
      final info = await FlutterTimezone.getLocalTimezone();
      tz.setLocalLocation(tz.getLocation(info.identifier));
    } catch (_) {
      tz.setLocalLocation(tz.getLocation('Asia/Tashkent'));
    }
    await _plugin.initialize(
        settings: const InitializationSettings(android: AndroidInitializationSettings('@mipmap/ic_launcher')));
    _ready = true;
  }

  Future<void> requestPermission() async {
    await _plugin
        .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()
        ?.requestNotificationsPermission();
  }

  NotificationDetails _details(String channel, String name) => NotificationDetails(
      android: AndroidNotificationDetails(channel, name, importance: Importance.defaultImportance));

  Future<void> _daily(int id, int hour, int minute, String title, String body, NotificationDetails d) async {
    final now = tz.TZDateTime.now(tz.local);
    var at = tz.TZDateTime(tz.local, now.year, now.month, now.day, hour, minute);
    if (!at.isAfter(now)) at = at.add(const Duration(days: 1));
    await _plugin.zonedSchedule(
      id: id, title: title, body: body, scheduledDate: at, notificationDetails: d,
      androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
      matchDateTimeComponents: DateTimeComponents.time,
    );
  }

  /// Water: every [everyHours] from [fromHour] to [toHour].
  Future<void> scheduleWater({required bool on, int fromHour = 9, int toHour = 21, int everyHours = 2}) async {
    await init();
    for (var i = 0; i < 20; i++) {
      await _plugin.cancel(id: _waterBase + i);
    }
    if (!on) return;
    final d = _details('water', 'Suv eslatmalari');
    var i = 0;
    for (var h = fromHour; h <= toHour && i < 20; h += everyHours, i++) {
      await _daily(_waterBase + i, h, 0, 'Suv ichish vaqti', 'Bir stakan suv iching va ilovada belgilang', d);
    }
  }

  /// Habits with a time ("HH:mm").
  Future<void> scheduleHabits(List<({String id, String name, String time})> habits) async {
    await init();
    for (var i = 0; i < 100; i++) {
      await _plugin.cancel(id: _habitBase + i);
    }
    final d = _details('habits', 'Odatlar eslatmalari');
    for (var i = 0; i < habits.length && i < 100; i++) {
      final p = habits[i].time.split(':');
      await _daily(_habitBase + i, int.parse(p[0]), int.parse(p[1]), 'Odat vaqti', habits[i].name, d);
    }
  }
}
