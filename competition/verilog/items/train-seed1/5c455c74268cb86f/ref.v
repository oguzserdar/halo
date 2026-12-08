module logic_a86541 (
    input clk,
    input reset_n,
    input shift,
    input sin,
    output reg [5:0] data
);
  always @(posedge clk) begin
    if (!reset_n) data <= 6'd0;
    else if (shift) data <= {data[4:0], sin};
  end
endmodule
