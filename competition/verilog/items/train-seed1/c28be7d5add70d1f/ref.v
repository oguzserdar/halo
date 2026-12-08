module unit_0a6057 (
    input clk,
    input reset_n,
    input enable,
    output reg [2:0] value,
    output tick
);
  wire last = (value == 3'd0);
  always @(posedge clk) begin
    if (!reset_n) begin value <= 3'd4; end
    else begin
      if (enable) value <= last ? 3'd4 : value - 1'b1;
    end
  end
  assign tick = last;
endmodule
