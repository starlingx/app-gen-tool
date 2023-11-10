from app_gen_tool.common import to_camel_case


class TestCameCase:

    def setup_class(cls):
        pass

    def teardown_class(cls):
        pass

    def test_camel_case(self):

        input_string = "ThisIsAString"
        output_string = to_camel_case(input_string)

        assert output_string == input_string.lower()

