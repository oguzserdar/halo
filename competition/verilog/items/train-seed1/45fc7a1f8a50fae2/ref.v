module block_a18965 (
    input clk,
    input reset,
    input shift,
    input sin,
    output reg [4:0] data
);
  always @(posedge clk) begin
    if (reset) data <= 5'd0;
    else if (shift) data <= {sin, data[4:1]};
  end
endmodule
