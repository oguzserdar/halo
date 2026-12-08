module engine_bde525 (
    input clk,
    input reset,
    input shift,
    input sin,
    output reg [3:0] data
);
  always @(posedge clk) begin
    if (reset) data <= 4'd0;
    else if (shift) data <= {data[2:0], sin};
  end
endmodule
