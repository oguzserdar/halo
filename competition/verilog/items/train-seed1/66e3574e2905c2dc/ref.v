module core_48e851 (
    input clk,
    input rst,
    input en,
    output reg [2:0] count,
    output wrap
);
  reg t;
  wire last = (count == 3'd0);
  always @(posedge clk) begin
    if (rst) begin count <= 3'd5; t <= 1'b0; end
    else begin
      t <= en && last;
      if (en) count <= last ? 3'd5 : count - 1'b1;
    end
  end
  assign wrap = t;
endmodule
