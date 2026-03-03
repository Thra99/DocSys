from django_elasticsearch_dsl import Document as ESDocument, fields
from django_elasticsearch_dsl.registries import registry
from .models import Document

@registry.register_document
class DocumentIndex(ESDocument):
    # 将外键关联的字段映射到 ES 中
    folder_id = fields.IntegerField(attr='folder_id')
    creator_name = fields.TextField(attr='creator.username')

    class Index:
        # 在 Elasticsearch 中创建的索引名称
        name = 'documents' 
        settings = {'number_of_shards': 1, 'number_of_replicas': 0}

    class Django:
        model = Document # 关联的 Django 数据模型
        # 这些字段的内容会被存入 Elasticsearch 用于全文检索
        fields = [
            'id',
            'title',
            'content',
            'visibility_level',
        ]