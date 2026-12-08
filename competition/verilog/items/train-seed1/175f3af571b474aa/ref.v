module path_a9d908 (
    input clk,
    input reset,
    input shift,
    input sin,
    output reg [4:0] data
);
  always @(posedge clk) begin
    if (reset) data <= 5'd0;
    else if (shift) data <= {data[3:0], sin};
  end
endmodule
