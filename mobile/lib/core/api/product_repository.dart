import '../models/product.dart';
import 'api_client.dart';

class ProductRepository {
  const ProductRepository(this._client);
  final ApiClient _client;

  Future<Product> getByBarcode(String barcode) async {
    final res = await _client.get('/api/v1/products/barcode/$barcode');
    return Product.fromJson(res['data'] as Map<String, dynamic>);
  }

  Future<Product> getById(String productId) async {
    final res = await _client.get('/api/v1/products/$productId');
    return Product.fromJson(res['data'] as Map<String, dynamic>);
  }

  Future<ProductNutrition?> getNutrition(String productId) async {
    final res = await _client.get('/api/v1/products/$productId/nutrition');
    final data = res['data'];
    if (data == null) return null;
    return ProductNutrition.fromJson(data as Map<String, dynamic>);
  }

  Future<List<ProductIngredient>> getIngredients(String productId) async {
    final res = await _client.get('/api/v1/products/$productId/ingredients');
    final list = res['data'] as List<dynamic>;
    return list
        .map((e) => ProductIngredient.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<Product>> search(String query) async {
    final res = await _client.get('/api/v1/products/search?q=${Uri.encodeComponent(query)}');
    final list = res['data'] as List<dynamic>;
    return list.map((e) => Product.fromJson(e as Map<String, dynamic>)).toList();
  }
}
