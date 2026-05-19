import 'package:flutter/material.dart';
import 'takvim/takvim_screen.dart';
import 'ictihat/ictihat_screen.dart';
import 'ocr/ocr_screen.dart';
import 'profil/profil_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _selectedIndex = 0;
  String? _ictihatSorgu;

  void _handleIctihatAra(String sorgu) {
    setState(() {
      _selectedIndex = 1;
      _ictihatSorgu = sorgu;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(
        index: _selectedIndex,
        children: [
          const TakvimScreen(),
          IctihatScreen(baslangicSorgu: _ictihatSorgu),
          OcrScreen(onIctihatAra: _handleIctihatAra),
          const ProfilScreen(),
        ],
      ),
      bottomNavigationBar: BottomNavigationBar(
        type: BottomNavigationBarType.fixed,
        currentIndex: _selectedIndex,
        onTap: (i) => setState(() => _selectedIndex = i),
        items: const [
          BottomNavigationBarItem(
            icon: Icon(Icons.calendar_today),
            label: 'Takvim',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.gavel),
            label: 'İçtihat',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.document_scanner),
            label: 'OCR',
          ),
          BottomNavigationBarItem(
            icon: Icon(Icons.person),
            label: 'Profil',
          ),
        ],
      ),
    );
  }
}
