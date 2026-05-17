// This is a basic Flutter widget test.

import 'package:flutter_test/flutter_test.dart';

import 'package:jussi_mobile/main.dart';

void main() {
  testWidgets('JussiApp smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const JussiApp());
    expect(find.text('Giriş Yap'), findsOneWidget);
  });
}
