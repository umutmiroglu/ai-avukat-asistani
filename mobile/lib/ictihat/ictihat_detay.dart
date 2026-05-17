// mobile/lib/ictihat/ictihat_detay.dart
import 'package:flutter/material.dart';
import 'ictihat_service.dart';

class IctihatDetay extends StatelessWidget {
  final IctihatSonuc sonuc;
  const IctihatDetay({super.key, required this.sonuc});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(sonuc.baslik, overflow: TextOverflow.ellipsis)),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(sonuc.tarih,
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(color: Colors.grey)),
            const SizedBox(height: 12),
            Text(sonuc.ozet, style: Theme.of(context).textTheme.bodyLarge),
          ],
        ),
      ),
    );
  }
}
