// mobile/lib/takvim/durusma_ekle.dart
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'takvim_service.dart';

class DurusmaEkle extends StatefulWidget {
  final TakvimService service;
  const DurusmaEkle({super.key, required this.service});

  @override
  State<DurusmaEkle> createState() => _DurusmaEkleState();
}

class _DurusmaEkleState extends State<DurusmaEkle> {
  final _davaCtrl = TextEditingController();
  final _mahkemeCtrl = TextEditingController();
  final _aciklamaCtrl = TextEditingController();
  DateTime? _seciliTarih;
  bool _kaydediliyor = false;

  Future<void> _tarihSec() async {
    final tarih = await showDatePicker(
      context: context,
      initialDate: DateTime.now().add(const Duration(days: 1)),
      firstDate: DateTime.now(),
      lastDate: DateTime.now().add(const Duration(days: 365 * 2)),
    );
    if (tarih == null || !mounted) return;
    final saat = await showTimePicker(
      context: context,
      initialTime: const TimeOfDay(hour: 9, minute: 0),
    );
    if (saat == null) return;
    setState(() {
      _seciliTarih = DateTime(
          tarih.year, tarih.month, tarih.day, saat.hour, saat.minute);
    });
  }

  Future<void> _kaydet() async {
    if (_davaCtrl.text.isEmpty || _mahkemeCtrl.text.isEmpty || _seciliTarih == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Tüm alanları doldurun.')),
      );
      return;
    }
    setState(() => _kaydediliyor = true);
    final iso = DateFormat("yyyy-MM-dd'T'HH:mm:ss").format(_seciliTarih!);
    final d = await widget.service.ekle(
      davaAdi: _davaCtrl.text.trim(),
      mahkeme: _mahkemeCtrl.text.trim(),
      tarih: iso,
      aciklama: _aciklamaCtrl.text.trim(),
    );
    if (!mounted) return;
    setState(() => _kaydediliyor = false);
    if (d != null) {
      Navigator.pop(context, true);
    } else {
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Kaydedilemedi.')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Yeni Duruşma')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            TextField(
                controller: _davaCtrl,
                decoration: const InputDecoration(
                    labelText: 'Dava Adı', border: OutlineInputBorder())),
            const SizedBox(height: 12),
            TextField(
                controller: _mahkemeCtrl,
                decoration: const InputDecoration(
                    labelText: 'Mahkeme', border: OutlineInputBorder())),
            const SizedBox(height: 12),
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(_seciliTarih == null
                  ? 'Tarih ve Saat Seç'
                  : DateFormat('d MMMM yyyy HH:mm', 'tr_TR').format(_seciliTarih!)),
              trailing: const Icon(Icons.calendar_today),
              onTap: _tarihSec,
            ),
            const SizedBox(height: 12),
            TextField(
                controller: _aciklamaCtrl,
                maxLines: 3,
                decoration: const InputDecoration(
                    labelText: 'Açıklama (opsiyonel)',
                    border: OutlineInputBorder())),
            const SizedBox(height: 24),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: _kaydediliyor ? null : _kaydet,
                child: _kaydediliyor
                    ? const CircularProgressIndicator(strokeWidth: 2)
                    : const Text('Kaydet'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
